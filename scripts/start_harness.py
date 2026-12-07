"""Start the dashboard with this Python and open the browser. No Node.js."""
import os
import socket
import subprocess
import sys
import time
import webbrowser
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root / "addin/NewFusionExtension"))
    from nfe.config import load
    cfg = load(str(root / "config/config.json"))
    port = int(cfg["api"].get("harness_port", 8765))
    host = "127.0.0.1"
    def reachable():
        try:
            with socket.create_connection((host, port), timeout=0.5):
                return True
        except OSError:
            return False
    if not reachable():
        (root / "logs").mkdir(exist_ok=True)
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
        with (root / "logs/harness-startup.log").open("ab") as log:
            subprocess.Popen([sys.executable, str(root / "harness/server.py")], cwd=str(root),
                             stdin=subprocess.DEVNULL, stdout=log, stderr=log, creationflags=flags,
                             start_new_session=os.name != "nt")
        deadline = time.monotonic() + 15
        while not reachable():
            if time.monotonic() >= deadline:
                print("Harness did not start. Check logs/harness-startup.log", file=sys.stderr)
                return 1
            time.sleep(0.25)
    url = "http://%s:%d/" % (host, port)
    print("Dashboard:", url)
    webbrowser.open(url)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
