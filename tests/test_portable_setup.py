import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

import helpers


class PortableSetup(unittest.TestCase):
    def test_configure_relocates_runtime_without_losing_model_rules(self):
        """A relocated checkout gets the new Python/helper paths while retaining rules and a config backup."""
        spec = importlib.util.spec_from_file_location("configure_pc", Path(helpers.ROOT) / "scripts/configure_pc.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory(prefix="nfe moved pc ") as temporary:
            root = Path(temporary).resolve()
            (root / "config").mkdir()
            (root / "addin/NewFusionExtension").mkdir(parents=True)
            original = {"rules": [{"id": "keep-model-rule"}], "processing": {"save_model": True}, "api": {}}
            config = root / "config/config.json"
            config.write_text(json.dumps(original), encoding="utf-8")
            python = root / "approved python/python.exe"
            module.configure(root, python)
            result = json.loads(config.read_text())
            self.assertEqual(result["rules"], original["rules"])
            self.assertTrue(result["processing"]["save_model"])
            self.assertTrue(result["processing"]["validate_pdf_identity"])
            self.assertEqual(result["processing"]["pdf_text_extractor"], [str(python), str(root / "scripts/pdf_text.py")])
            self.assertEqual((root / "addin/NewFusionExtension/nfe_home.txt").read_text().strip(), str(root))
            self.assertEqual(json.loads((root / "config/config.before-pc-setup.json.bak").read_text()), original)
            for directory in ("dropbox/inbox", "dropbox/processing", "dropbox/done", "dropbox/failed",
                              "output", "logs", "state", "machine_drops/anderson", "machine_drops/gannomat",
                              "network_mirror/output", "network_mirror/gcode", "network_mirror/drilling"):
                self.assertTrue((root / directory).is_dir(), directory)
