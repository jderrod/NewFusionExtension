import os
import unittest
from types import SimpleNamespace as Obj
from unittest import mock

import helpers
from helpers import FakeOps, Sandbox, order
from nfe import order_control
from nfe.engine import Sleep, WaitFor
from nfe.file_access import prepare_file
from nfe.jsonio import read_json, write_json_atomic
from nfe.ops_base import OpsError

import sys
sys.path.insert(0, os.path.join(helpers.ROOT, "harness"))
import server


class ImmediateCancellation(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()

    def tearDown(self):
        self.sb.cleanup()

    def active_engine(self):
        self.sb.drop("cancel.json", order(doors=3))
        ops = FakeOps(helpers.standard_files())
        eng = self.sb.make_engine(ops)
        eng.set_inbox_hint(True)
        for _ in range(100):
            eng.tick()
            if eng.state.get("component"):
                return eng
            self.sb.clock.t += 0.5
        self.fail("Component did not start")

    def assert_cancelled(self):
        self.assertFalse(self.sb.paths.processing and os.listdir(self.sb.paths.processing))
        report = read_json(os.path.join(self.sb.paths.failed, "cancel.report.json"))
        self.assertEqual(report["summary"]["status"], "cancelled")
        self.assertTrue(all(c["status"] == "cancelled" for c in report["components"]))
        self.assertNotIn("outputs", report)

    def test_cancel_interrupts_sleep_without_advancing_clock(self):
        """Cancellation bypasses a long sleep and persists a paused cancelled order in one tick."""
        eng = self.active_engine()
        eng._task._wait = Sleep(10000)
        eng._task._until = self.sb.clock() + 10000
        now = self.sb.clock()
        self.assertTrue(eng.cancel_order())
        eng.tick()
        self.assertEqual(self.sb.clock(), now)
        self.assert_cancelled()
        self.assertTrue(eng.paused)
        self.assertFalse(eng.busy())
        # Restarting the add-in must neither resume this order nor claim the next one.
        self.sb.drop("next.json", order())
        again = self.sb.make_engine(FakeOps(helpers.standard_files()))
        again.set_inbox_hint(True)
        again.tick()
        self.assertTrue(again.paused)
        self.assertTrue(os.path.isfile(os.path.join(self.sb.paths.inbox, "next.json")))

    def test_cancel_bypasses_wait_condition_and_preserves_completed_component(self):
        """A shared cancellation bypasses even a failing wait predicate and retains completed results."""
        eng = self.active_engine()
        path = os.path.join(self.sb.paths.processing, "cancel.json")
        checkpoint = eng.dropbox.load_checkpoint(path)
        checkpoint["components"]["D3"] = {"status": "done", "pdf": "existing.pdf"}
        eng.dropbox.save_checkpoint(path, checkpoint)
        def must_not_poll():
            self.fail("Cancellation polled a blocked Fusion condition")
        eng._task._wait = WaitFor(must_not_poll, 10000)
        eng._task._until = self.sb.clock() + 10000
        order_control.request_cancel(self.sb.paths, "cancel.json")
        eng.tick()
        report = read_json(os.path.join(self.sb.paths.failed, "cancel.report.json"))
        self.assertEqual(report["summary"]["done"], 1)
        self.assertEqual(report["components"][2]["pdf"], "existing.pdf")
        self.assertTrue(eng.paused)
        eng.resume()
        self.assertFalse(order_control.current(self.sb.paths)["paused"])
        self.assertEqual(eng._task.name, "gc")

    def test_pending_request_is_finished_after_addin_restart(self):
        """An add-in starting with a durable cancellation finalizes it while remaining paused."""
        self.sb.drop("cancel.json", order())
        from nfe.dropbox import Dropbox
        Dropbox(self.sb.paths).claim("cancel.json")
        order_control.request_cancel(self.sb.paths, "cancel.json")
        eng = self.sb.make_engine(FakeOps(helpers.standard_files()))
        self.assertTrue(eng.has_work())
        eng.tick()
        self.assert_cancelled()

    def test_blocked_native_call_stops_only_the_owned_fusion_and_finalizes(self):
        """The watchdog stops the identified blocked Fusion process, cancels durably, and suppresses auto-restart."""
        self.active_engine()
        killed = []
        h = server.Harness(self.sb.root, kill_fn=lambda pid: killed.append(pid) or True)
        try:
            h.cancel_grace_s = 0
            request = order_control.request_cancel(self.sb.paths, "cancel.json")
            with mock.patch.object(server.winproc, "find_pids", return_value=[123, 999]), \
                 mock.patch.object(server.winproc, "wait_for_exit", return_value=True):
                h._cancel_worker(request, 123)
            self.assertEqual(killed, [123])
            self.assert_cancelled()
            self.assertIsNone(h.check_policies())
        finally:
            h.close()

    def test_failed_force_stop_keeps_request_pending_and_does_not_move_order(self):
        """A failed process stop leaves cancellation pending and never claims that the order has stopped."""
        self.active_engine()
        h = server.Harness(self.sb.root, kill_fn=lambda pid: False)
        try:
            h.cancel_grace_s = 0
            request = order_control.request_cancel(self.sb.paths, "cancel.json")
            with mock.patch.object(server.winproc, "find_pids", return_value=[123]):
                h._cancel_worker(request, 123)
            self.assertEqual(order_control.current(self.sb.paths)["status"], "requested")
            self.assertTrue(os.path.isfile(os.path.join(self.sb.paths.processing, "cancel.json")))
            self.assertIsNone(h.check_policies())
        finally:
            h.close()

    def test_addin_cancel_api_does_not_wait_for_ui_thread(self):
        """The add-in control endpoint writes cancellation without engine.submit or Fusion calls."""
        from nfe.api_server import ApiServer
        eng = self.active_engine()
        api = ApiServer(eng, eng.ops, eng.state, lambda: eng.cfg, 0)
        with mock.patch.object(eng, "submit", side_effect=AssertionError("blocked UI thread")):
            status, result = api.route("POST", "/api/control", {}, {"action": "cancel"})
        self.assertEqual(status, 200)
        self.assertTrue(result["ok"])


class OwningTeamAccess(unittest.TestCase):
    def test_switches_to_owning_team_before_open_or_save(self):
        """File preparation selects the owning team instead of opening in a different active hub."""
        owner = Obj(id="owner", name="Model team")
        data = Obj(activeHub=Obj(id="other"))
        file = Obj(name="Model", parentProject=Obj(parentHub=owner), isReadOnly=False)
        prepare_file(data, file)
        self.assertIs(data.activeHub, owner)

    def test_read_only_file_fails_with_actionable_error(self):
        """Read-only models stop with a team/edit-permission explanation before opening or changing parameters."""
        owner = Obj(id="owner", name="Model team")
        data = Obj(activeHub=owner)
        file = Obj(name="Model", parentProject=Obj(parentHub=owner), isReadOnly=True)
        with self.assertRaisesRegex(OpsError, "read-only in team Model team"):
            prepare_file(data, file)

    def test_refused_team_switch_does_not_proceed(self):
        """Fusion refusing a hub switch yields an explicit error instead of a later modal ownership warning."""
        class Data:
            @property
            def activeHub(self):
                return Obj(id="other")
            @activeHub.setter
            def activeHub(self, value):
                pass
        owner = Obj(id="owner", name="Model team")
        file = Obj(name="Model", parentProject=Obj(parentHub=owner), isReadOnly=False)
        with self.assertRaisesRegex(OpsError, "Select the owning team"):
            prepare_file(Data(), file)


class HarnessControlRoutes(unittest.TestCase):
    def setUp(self):
        self.sb = Sandbox()
        self.kill = mock.Mock()
        self.launch = mock.Mock()
        self.h = server.Harness(self.sb.root, kill_fn=self.kill, launch_fn=self.launch)

    def tearDown(self):
        self.h.close()
        self.sb.cleanup()

    def test_cancel_route_returns_without_contacting_blocked_addin(self):
        """The harness cancellation route persists the request and starts a worker without an add-in HTTP call."""
        self.sb.drop("cancel.json", order())
        self.h.dropbox.claim("cancel.json")
        with mock.patch.object(self.h, "addin", side_effect=AssertionError("Blocked add-in")), \
             mock.patch.object(server.threading, "Thread") as worker:
            result = server.route(self.h, "POST", "/api/control", {}, {"action": "cancel"})
        self.assertTrue(result["ok"])
        worker.return_value.start.assert_called_once()
        self.assertTrue(order_control.current(self.sb.paths)["paused"])
        self.kill.assert_not_called()

    def test_no_active_order_does_not_stop_fusion(self):
        """Cancel with no active order returns a conflict without creating a pause or stopping Fusion."""
        with self.assertRaises(server.HttpError) as raised:
            self.h.cancel_order()
        self.assertEqual(raised.exception.status, 409)
        self.assertEqual(order_control.current(self.sb.paths), {})
        self.kill.assert_not_called()

    def test_stop_harness_endpoint_stops_http_server_without_touching_fusion(self):
        """The restart helper's shutdown request stops the HTTP service while leaving Fusion alone."""
        import json
        import threading
        import urllib.request
        httpd = server.serve(self.h, "127.0.0.1", 0)
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            request = urllib.request.Request("http://127.0.0.1:%d/api/control" % httpd.server_address[1],
                                             data=json.dumps({"action": "stop_harness"}).encode(),
                                             headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(request, timeout=3) as response:
                self.assertTrue(json.load(response)["ok"])
            thread.join(2)
            self.assertFalse(thread.is_alive())
            self.kill.assert_not_called()
            self.launch.assert_not_called()
        finally:
            httpd.shutdown()
            httpd.server_close()
