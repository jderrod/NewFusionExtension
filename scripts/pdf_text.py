"""pdftotext-compatible adapter for an external Python with pypdf installed.

Keeps PDF parsing dependencies out of Fusion's embedded Python.
"""
import argparse
import logging
import sys
from pypdf import PdfReader

parser = argparse.ArgumentParser()
parser.add_argument("-enc", default="UTF-8")
parser.add_argument("input")
parser.add_argument("output", choices=["-"])
args = parser.parse_args()
logging.getLogger("pypdf").setLevel(logging.ERROR)
text = "\n".join(page.extract_text() or "" for page in PdfReader(args.input).pages)
sys.stdout.buffer.write(text.encode(args.enc))
