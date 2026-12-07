"""Configure this checkout for the Python running this script; no downloads."""
import argparse
import importlib.util
import json
import os
import shutil
import sys
from pathlib import Path


def configure(root, python):
    root = Path(root).resolve()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "addin/NewFusionExtension"))
    from nfe.paths import Paths
    path = root / "config/config.json"
    cfg = json.loads(path.read_text(encoding="utf-8-sig"))
    cfg.setdefault("processing", {}).update(
        validate_pdf_identity=True,
        pdf_text_extractor=[str(python), str(root / "scripts/pdf_text.py")],
    )
    pythonw = Path(python).with_name("pythonw.exe")
    cfg.setdefault("api", {})["harness_python"] = str(pythonw if pythonw.is_file() else python)
    backup = path.with_name("config.before-pc-setup.json.bak")
    if not backup.exists():
        shutil.copy2(path, backup)
    temporary = path.with_suffix(".json.setup-tmp")
    temporary.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    os.replace(temporary, path)
    (root / "addin/NewFusionExtension/nfe_home.txt").write_text(str(root) + "\n", encoding="utf-8")
    paths = Paths.from_config(str(root), cfg).ensure()
    for relative in ("machine_drops/anderson", "machine_drops/gannomat", "drawing_test", "scenarios"):
        (root / relative).mkdir(parents=True, exist_ok=True)
    for value in (cfg.get("drops") or {}).values():
        if value and not str(value).startswith(("\\\\", "//")):
            directory = Path(value)
            (directory if directory.is_absolute() else root / directory).mkdir(parents=True, exist_ok=True)
    location = cfg.get("location") or {}
    if location.get("mode", "local") == "local":
        mirror = (location.get("local") or {}).get("mirror_root") or "network_mirror"
        if not str(mirror).startswith(("\\\\", "//")):
            mirror_path = Path(mirror)
            if not mirror_path.is_absolute():
                mirror_path = root / mirror_path
            for name in ("gcode", "drilling", "output", "order_completed", "order_failed"):
                (mirror_path / name).mkdir(parents=True, exist_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Check dependencies without changing configuration")
    args = parser.parse_args()
    print("Python:", sys.executable)
    missing = [name for name in ("pypdf", "pypdfium2") if importlib.util.find_spec(name) is None]
    if missing:
        print('Missing %s. Run: py -3 -m pip install -r requirements.txt' % ", ".join(missing), file=sys.stderr)
        print('For offline installation, see docs/MOVING_TO_ANOTHER_PC.md.', file=sys.stderr)
        return 1
    if not args.check:
        configure(Path(__file__).resolve().parents[1], Path(sys.executable).resolve())
        print("Configured this PC's Python, PDF validator, add-in pointer, and runtime directories.")
    print("Dependencies ready. No Node.js or npm is required.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
