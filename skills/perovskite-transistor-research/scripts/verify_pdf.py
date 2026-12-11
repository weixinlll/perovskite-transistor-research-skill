"""Verify PDF files: header, page count, DOI, text length and SHA-256."""

import argparse
import hashlib
import json
from pathlib import Path
import re

DOI_RE = re.compile(r"10\.\d{4,9}/[-._;()/:A-Za-z0-9]+", re.I)


def inspect(path, expected_doi=None):
    raw = path.read_bytes()
    result = {
        "path": str(path),
        "size_bytes": len(raw),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "pdf_header": raw.startswith(b"%PDF-"),
    }
    if not result["pdf_header"]:
        return result
    try:
        import pymupdf
    except ImportError:
        result["error"] = "PyMuPDF not installed; skipped page/text checks"
        return result
    with pymupdf.open(path) as doc:
        result["pages"] = doc.page_count
        first_pages = "\n".join(doc[i].get_text() for i in range(min(2, doc.page_count)))
        result["doi_candidates"] = sorted(set(DOI_RE.findall(first_pages)))
        result["first_pages_text_chars"] = len(first_pages.strip())
        if expected_doi:
            result["expected_doi"] = expected_doi.lower()
            result["doi_match"] = any(expected_doi.lower() in value.lower() for value in result["doi_candidates"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pdfs", nargs="+", type=Path)
    parser.add_argument("--doi", action="append", default=[], help="Expected DOI for the corresponding PDF")
    args = parser.parse_args()
    if args.doi and len(args.doi) != len(args.pdfs):
        parser.error("--doi count must match PDF count")
    expected = args.doi or [None] * len(args.pdfs)
    print(json.dumps([inspect(path, doi) for path, doi in zip(args.pdfs, expected)], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
