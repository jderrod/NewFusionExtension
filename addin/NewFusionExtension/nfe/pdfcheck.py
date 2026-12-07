"""Check a provisional PDF's printed identity before publishing it."""
import subprocess
import shutil
import os
from pathlib import Path


def validate_identity(path, executable, order_id, component_id, series_id):
    if not executable:
        raise ValueError("PDF identity validation requires processing.pdf_text_extractor")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    command = list(executable) if isinstance(executable, (list, tuple)) else [executable]
    if executable == "auto":
        root = Path(__file__).resolve().parents[3]
        venv = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        if venv.is_file():
            command = [str(venv)]
        elif shutil.which("py"):
            command = [shutil.which("py"), "-3"]
        elif shutil.which("python3") or shutil.which("python"):
            command = [shutil.which("python3") or shutil.which("python")]
        else:
            raise ValueError("No external Python found; run scripts/configure_pc.py with your installed Python")
        command.append(str(root / "scripts/pdf_text.py"))
    result = subprocess.run(command + ["-enc", "UTF-8", path, "-"],
                            capture_output=True, timeout=30, creationflags=flags)
    if result.returncode:
        raise ValueError("PDF text extraction failed: " + result.stderr.decode("utf-8", "replace")[:500])
    text = "".join(result.stdout.decode("utf-8", "replace").split())
    expected = {"order": order_id, "component": component_id, "series": series_id}
    missing = [name + "=" + str(value) for name, value in expected.items()
               if value and "".join(str(value).split()) not in text]
    if "INVALIDINPUT" in text.upper():
        missing.append("valid input status (drawing reports INVALID INPUT)")
    return {"ok": not missing, "missing": missing, "expected": expected}
