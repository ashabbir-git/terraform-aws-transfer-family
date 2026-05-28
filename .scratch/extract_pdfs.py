#!/usr/bin/env python3
"""Extract text from claim PDFs"""
import sys
from pypdf import PdfReader

def extract(pdf_path):
    reader = PdfReader(pdf_path)
    text = ""
    for i, page in enumerate(reader.pages):
        text += f"\n--- Page {i+1} ---\n"
        text += page.extract_text()
    return text

if __name__ == "__main__":
    for path in sys.argv[1:]:
        print(f"\n========= {path} =========")
        print(extract(path))
