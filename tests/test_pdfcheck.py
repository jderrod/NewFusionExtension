import subprocess
from pathlib import Path
import unittest
from unittest import mock

import helpers
from nfe.pdfcheck import validate_identity


class PDFIdentity(unittest.TestCase):
    def test_auto_extractor_uses_project_helper_and_python_launcher(self):
        """Auto extraction finds the helper relative to the checkout, without a PC-specific path."""
        with mock.patch("nfe.pdfcheck.shutil.which", side_effect=lambda name: "C:/Python/py.exe" if name == "py" else None), \
                mock.patch("nfe.pdfcheck.Path.is_file", return_value=False), \
                mock.patch("nfe.pdfcheck.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"123 S1 2X82G", b"")) as run:
            self.assertTrue(validate_identity("p.pdf", "auto", "123", "S1", "2X82G")["ok"])
        command = run.call_args.args[0]
        self.assertEqual(command[:2], ["C:/Python/py.exe", "-3"])
        self.assertEqual(Path(command[2]), Path(helpers.ROOT) / "scripts/pdf_text.py")

    def test_uses_printed_text_and_all_expected_tags(self):
        """Whitespace in printed tags is allowed but an old component ID is rejected."""
        with mock.patch("nfe.pdfcheck.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"ORDER 123 SERIES 2X82G COMPONENT 1-S1-123", b"")):
            self.assertTrue(validate_identity("p.pdf", "extractor", "123", "1-S1-123", "2X82G")["ok"])
            self.assertFalse(validate_identity("p.pdf", "extractor", "124", "1-S1-124", "2X82G")["ok"])

    def test_extraction_failure_is_not_accepted(self):
        """A failed PDF extractor cannot be mistaken for a valid empty drawing."""
        with mock.patch("nfe.pdfcheck.subprocess.run", return_value=subprocess.CompletedProcess([], 1, b"", b"bad PDF")):
            with self.assertRaisesRegex(ValueError, "extraction failed"):
                validate_identity("p.pdf", "extractor", "123", "S1", "2X82G")

    def test_printed_invalid_input_blocks_correct_identity(self):
        """A drawing's own INVALID INPUT note blocks publication even when all tags match."""
        with mock.patch("nfe.pdfcheck.subprocess.run", return_value=subprocess.CompletedProcess([], 0, b"123 S1 2X82G Notes: INVALID INPUT", b"")):
            result = validate_identity("p.pdf", "extractor", "123", "S1", "2X82G")
            self.assertFalse(result["ok"])
            self.assertIn("INVALID INPUT", result["missing"][0])
