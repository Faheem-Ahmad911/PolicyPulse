"""
PDF Parser & Preprocessing Module for UBL Insurance Policies.
Extracts clean text with page numbers, document IDs, and section headings.
"""
import logging
import os
import re
from typing import List, Dict, Any
import fitz  # PyMuPDF

from services.ingestion.ocr import ocr_page

logger = logging.getLogger("policypulse.ingestion.parser")
MIN_TEXT_CHARS = 30


class PolicyDocumentParser:
    def __init__(self, raw_policies_dir: str):
        self.raw_policies_dir = raw_policies_dir

    def extract_policy_name(self, filename: str) -> str:
        """Derive readable policy name from filename."""
        base = os.path.splitext(filename)[0]
        # e.g., Motor-Insurance-Policy-Wording -> Motor Insurance
        name = base.replace("-Policy-Wording", "").replace("-", " ")
        return name.strip()

    def clean_text(self, text: str) -> str:
        """Cleans and standardizes raw extracted text."""
        # Normalize whitespace and excessive newlines
        text = re.sub(r'\r\n|\r', '\n', text)
        text = re.sub(r'[ \t]+', ' ', text)
        # Fix hyphenated line breaks (e.g., in- \n surance -> insurance)
        text = re.sub(r'(\w+)-\n(\w+)', r'\1\2', text)
        # Collapse multiple newlines into double newlines
        text = re.sub(r'\n{3,}', '\n\n', text)
        return text.strip()

    def detect_section(self, text: str) -> str:
        """Basic heuristic to detect prominent insurance section headings."""
        lines = text.split('\n')
        for line in lines[:5]:
            cleaned_line = line.strip()
            # Check for Section / Clause / Article headers
            if re.match(r'^(SECTION|CLAUSE|ARTICLE|PART|SCHEDULE)\s+[0-9IVX]+', cleaned_line, re.IGNORECASE):
                return cleaned_line
            if any(kw in cleaned_line.upper() for kw in ["EXCLUSIONS", "COVERAGE", "DEFINITIONS", "CONDITIONS", "BENEFITS"]):
                return cleaned_line
        return "General Terms"

    def parse_pdf(self, file_path: str) -> List[Dict[str, Any]]:
        """
        Parses a single PDF and returns a list of page dicts.
        """
        filename = os.path.basename(file_path)
        doc_id = os.path.splitext(filename)[0]
        policy_name = self.extract_policy_name(filename)

        doc = fitz.open(file_path)
        pages_data = []

        current_section = "General Terms"
        for page_idx in range(len(doc)):
            page = doc[page_idx]
            raw_text = page.get_text("text")
            used_ocr = False
            if len(raw_text.strip()) < MIN_TEXT_CHARS:
                # Scanned page with no text layer: fall back to API OCR
                try:
                    raw_text = ocr_page(page, doc_id, page_idx + 1)
                    used_ocr = True
                except Exception as exc:
                    logger.error("OCR failed for %s page %d: %s", filename, page_idx + 1, exc)
                    print(f"[!] OCR failed for '{filename}' page {page_idx + 1}: {exc}")
                    continue
            cleaned = self.clean_text(raw_text)

            if not cleaned or len(cleaned) < MIN_TEXT_CHARS:
                continue

            detected_sec = self.detect_section(cleaned)
            if detected_sec != "General Terms":
                current_section = detected_sec

            pages_data.append({
                "document_id": doc_id,
                "policy_name": policy_name,
                "file_name": filename,
                "page": page_idx + 1,
                "section": current_section,
                "ocr": used_ocr,
                "text": cleaned
            })

        doc.close()
        return pages_data

    def parse_all(self) -> List[Dict[str, Any]]:
        """Parses all PDFs in the raw_policies directory."""
        all_pages = []
        files = [f for f in os.listdir(self.raw_policies_dir) if f.lower().endswith('.pdf')]
        print(f"[*] Found {len(files)} PDF files to parse.")

        for f in files:
            full_path = os.path.join(self.raw_policies_dir, f)
            try:
                parsed_pages = self.parse_pdf(full_path)
            except Exception as exc:
                # Invalid/corrupt document: log and continue with the rest
                logger.error("Failed to parse %s: %s", f, exc)
                print(f"[!] Skipping '{f}': failed to parse ({type(exc).__name__}: {exc})")
                continue
            all_pages.extend(parsed_pages)
            ocr_count = sum(1 for p in parsed_pages if p.get("ocr"))
            print(f"[✓] Parsed '{f}' -> {len(parsed_pages)} readable pages ({ocr_count} via OCR).")

        return all_pages


if __name__ == "__main__":
    current_dir = os.path.dirname(os.path.abspath(__file__))
    policies_dir = os.path.join(current_dir, "..", "..", "data", "raw_policies")
    parser = PolicyDocumentParser(policies_dir)
    results = parser.parse_all()
    print(f"\n[Total] Successfully parsed {len(results)} pages across all policies.")
