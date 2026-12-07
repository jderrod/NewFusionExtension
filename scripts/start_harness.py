"""Start the dashboard with this Python and open the browser. No Node.js."""
import os
import argparse
import json
import socket
import subprocess
import sys
import time
import webbrowser
import urllib.request
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--restart", action="store_true", help="Restart only the dashboard server, leaving Fusion running")
    args = parser.parse_args()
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
    if args.restart and reachable():
        request = urllib.request.Request("http://%s:%d/api/control" % (host, port),
                                         data=json.dumps({"action": "stop_harness"}).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                response.read()
        except Exception as exc:
            print("Cannot restart this server automatically: %s. Close the old harness process first." % exc,
                  file=sys.stderr)
            return 1
        deadline = time.monotonic() + 10
        while reachable():
            if time.monotonic() >= deadline:
                print("The old harness has not stopped; check logs/harness.log", file=sys.stderr)
                return 1
            time.sleep(0.1)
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
