# Move NewFusionExtension to another Windows PC

Node.js, npm, and a JavaScript build step are not required. The dashboard is
plain HTML/CSS/JavaScript served by Python. Fusion runs the add-in with its own
Python; the dashboard and PDF text validator use the standalone Python installed
on the PC. PDF validation uses `pypdf`; browser previews use `pypdfium2`, which
includes its PDF rendering library. Neither requires Node.js or a separate
Poppler installation.

## Install using the Python already on the destination PC

1. Clone the GitHub repository, or download its ZIP and extract it into a
   writable local folder. Git is not required when using the ZIP. Copying a
   browser shortcut alone does not copy the server.
2. Double-click `setup_pc.bat` to install the Python dependencies, configure this
   PC, and create the runtime folders. It uses `offline_wheels` if supplied.
   Alternatively, open a terminal in the extracted project folder and run:

   ```powershell
   py -3 -m pip install -r requirements.txt
   py -3 scripts/configure_pc.py
   ```

   If the PC uses `python` instead of the `py` launcher, replace `py -3` with
   `python`. The configure script performs no downloads. It preserves hub rules and
   processing settings, backs up the config, enables PDF identity checks, and
   replaces the previous PC's interpreter and project paths with this PC's paths.
   It creates the local inbox, processing, done, failed, output, logs, state,
   machine-drop, drawing-test and scenario directories. In Local mode it also
   creates the mirror directories. Configured UNC network shares are not created.
3. Register `addin/NewFusionExtension` in Fusion's Scripts and Add-Ins dialog,
   select the add-in and Run, and enable Run on Startup. The installer
   `scripts/install_addin.ps1` is an alternative when local policy permits it.
   Both the add-in folder and the rest of this project must remain together.
4. Double-click `start_harness.bat`, or run `py -3 scripts/start_harness.py`.
   If there is no `py` launcher, run `python scripts/start_harness.py` instead.
   Open <http://127.0.0.1:8765/> and verify Fusion running and add-in online.
5. Confirm hub/model access, post processor, toolpath tables, and Local/Remote
   settings before queuing an order. The new PC needs access to the same Autodesk
   hub and models. Network shares require that PC's existing network permissions.

## Update an existing clone

Close Fusion, open a terminal in the cloned project folder, and run `git pull`.
Run `setup_pc.bat`, then start Fusion again. If its registered add-in path points
to this same clone's `addin/NewFusionExtension` folder, no re-registration is
needed. If it points to a separate copy, remove that registration and add the
folder from this clone instead. Run only one registered copy of the add-in.

After starting Fusion, use PowerShell to check the active add-in's code and
project folders. Both paths should point into the checkout you updated.

```powershell
Invoke-RestMethod http://127.0.0.1:8766/api/status |
    Select-Object addin_code_dir, project_root, addin_started_at
```

An empty `addin_code_dir` means Fusion is running an older add-in build.
If `addin_code_dir` points to a different copy, stop that registration in
Fusion and run `addin/NewFusionExtension` from the updated checkout.

Double-click `restart_harness.bat` to restart only the Python dashboard server;
this leaves Fusion running. Refresh the browser afterward. If the existing server
predates this restart command, the script reports that it cannot stop it. For
that first upgrade, close its terminal window, or in Task Manager's Details tab
enable the Command line column and end only the Python/pythonw process whose
command line names this project's `harness/server.py`. Then run `start_harness.bat`.

## View an order's drawings

Open **Orders**, choose **Done**, **Failed**, or **Processing**, and search for the
order number or JSON filename. Click **Drawings** on the order row. The component
list and rendered page preview show that order's drawings together; selecting a
component switches the preview, and Previous/Next page handles multiple sheets.
The preview uses ordinary images so it also works in browsers that block embedded
PDF viewers. **Open PDF in new tab** opens the selected original PDF
at full browser size. Diagnostic drawings are marked **Needs review**. Use
**Refresh drawings** to pick up completed components while an order is running.
The local output-folder path is displayed above the viewer.

If the project folder or Python installation moves later, rerun
`scripts/configure_pc.py` using the intended Python. `--check` verifies Python
and the PDF dependencies without changing configuration.

## If pip downloads are blocked on the destination PC

On an internet-connected PC with Python, download the dependency wheel:

```powershell
py -3 -m pip download --only-binary=:all: -r requirements.txt -d offline_wheels
```

Copy `offline_wheels` alongside the project using an approved transfer method.
On the destination PC, install without accessing the internet:

```powershell
py -3 -m pip install --no-index --find-links offline_wheels -r requirements.txt
py -3 scripts/configure_pc.py
```

This does not bypass application restrictions: Python and any copied executable
must be permitted by the PC's IT policy. No Node.js download is involved.

## What to transfer

The repository includes the add-in, harness, static web UI, post processor,
configuration and documentation. For your current local configuration, copy
`config/config.json` and, if customized, `config/toolpath_profiles.json` from the
source PC before running the setup command. Never copy a running order's state
files onto another active production workstation.

To continue the same NC program-number sequence, stop order processing on the
source PC and transfer `state/nc_program_counter.txt` to the same relative path
on the destination PC before its first order. That counter is separate from
order checkpoints and status files.

The generated `output`, `dropbox`, `machine_drops`, `network_mirror`, `logs`,
`state`, `tmp` and `scenario_drawings` folders are not required to start a new PC.
Historical validation data already tracked by Git remains in the repository;
current generated drawings and orders are not part of the deployment commit.
