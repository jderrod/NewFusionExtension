"""Render a PDF page for the dashboard, using PDFium and standard-library PNG encoding."""
import argparse
import json
import struct
import zlib
import pypdfium2 as pdfium
import pypdfium2.raw as raw


def chunk(kind, data):
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xffffffff)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("input")
    parser.add_argument("output")
    parser.add_argument("--page", type=int, default=0)
    args = parser.parse_args()
    with pdfium.PdfDocument(args.input) as document:
        count = len(document)
        if not 0 <= args.page < count:
            raise ValueError("Page is outside the drawing")
        page = document[args.page]
        width, height = page.get_size()
        bitmap = page.render(scale=min(2.5, 2000 / max(width, height)),
                             force_bitmap_format=raw.FPDFBitmap_BGR, rev_byteorder=True)
        pixels = bytes(bitmap.buffer)
        scanlines = b"".join(b"\0" + pixels[y * bitmap.stride:y * bitmap.stride + bitmap.width * 3]
                              for y in range(bitmap.height))
        png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", bitmap.width, bitmap.height, 8, 2, 0, 0, 0))
        png += chunk(b"IDAT", zlib.compress(scanlines)) + chunk(b"IEND", b"")
        with open(args.output, "wb") as stream:
            stream.write(png)
        bitmap.close()
        page.close()
    print(json.dumps({"pages": count, "page": args.page}))


if __name__ == "__main__":
    main()
