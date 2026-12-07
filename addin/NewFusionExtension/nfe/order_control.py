"""Durable cancellation shared by the harness and Fusion, without Fusion API calls."""
import os
import time

from .dropbox import Dropbox
from .jsonio import read_json, write_json_atomic
from .orders import load_order_file


def control_path(paths):
    return os.path.join(paths.state, "order_control.json")


def current(paths):
    return read_json(control_path(paths)) or {}


def request_cancel(paths, name):
    if not name or os.path.basename(name) != name:
        raise ValueError("invalid order filename")
    value = {"name": name, "paused": True, "status": "requested", "requested_at": time.time()}
    write_json_atomic(control_path(paths), value)
    return value


def clear_pause(paths):
    value = current(paths)
    if value.get("status") == "requested":
        raise RuntimeError("Cancellation is still in progress")
    if value:
        value["paused"] = False
        write_json_atomic(control_path(paths), value)


def finish_cancel(paths, cfg):
    """Call only after the engine is stopped or its Fusion process has exited."""
    value = current(paths)
    if value.get("status") != "requested":
        return value
    name = value["name"]
    path = os.path.join(paths.processing, name)
    if os.path.isfile(path):
        db = Dropbox(paths)
        ocfg = cfg.get("orders", {})
        order = load_order_file(path, type_by_key=ocfg.get("type_by_key"),
                                type_by_prefix=ocfg.get("type_by_prefix"))
        checkpoint = db.load_checkpoint(path) or {}
        previous = checkpoint.get("components") or {}
        components = []
        for comp in order.components:
            result = dict(previous.get(comp.id) or {})
            result.update(id=comp.id, type=comp.type, series_id=comp.series_id)
            if result.get("status") not in ("done", "failed", "cancelled"):
                result.update(status="cancelled", error="Order cancelled by operator", pdf=None, gcode=None)
            components.append(result)
        done = sum(c["status"] == "done" for c in components)
        report = {"order_id": order.order_id, "source_file": name,
                  "started_at": checkpoint.get("started_at"), "finished_at": time.time(),
                  "summary": {"status": "cancelled", "order_id": order.order_id,
                              "done": done, "failed": len(components) - done, "total": len(components),
                              "output_dir": checkpoint.get("output_folder")},
                  "components": components}
        # Do not compile or deliver machine outputs from a cancelled order.
        final = db.finish(path, False, report)
        value["failed_name"] = os.path.basename(final)
    value.update(status="cancelled", finished_at=time.time())
    write_json_atomic(control_path(paths), value)
    return value
