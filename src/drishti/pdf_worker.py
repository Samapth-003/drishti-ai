"""Isolated PDF text worker. Parent caps input before spawn and enforces wall time."""
import io
import json
import resource
import sys


def main():
    resource.setrlimit(resource.RLIMIT_AS,(384*1024**2,384*1024**2))
    resource.setrlimit(resource.RLIMIT_CPU,(5,6))
    try:
        from pypdf import PdfReader
    except ImportError:
        return 3
    try:
        stream = sys.stdin.buffer.read(2_000_001)
        if len(stream)>2_000_000:
            return 1
        doc = PdfReader(io.BytesIO(stream),strict=True)
        if doc.is_encrypted or len(doc.pages)>80:
            return 1
        pages = [(i," ".join((p.extract_text() or "").split())[:2000]) for i,p in enumerate(doc.pages,1)]
        print(json.dumps(pages))
    except Exception:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
