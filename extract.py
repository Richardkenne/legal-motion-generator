"""
Extraction Pipeline for AI Legal Motion Generator.

Extracts structured legal fields from any input:
- PDF (text-based via pdfplumber, scanned via Claude Vision)
- Images (JPEG, PNG, TIFF, WEBP via Claude Vision)
- Raw text / plain files
"""

import base64
import json
import mimetypes
import sys
from pathlib import Path

import pdfplumber
from anthropic import Anthropic

# Fields to extract from legal documents
LEGAL_FIELDS = [
    "plaintiff_name",
    "defendant_name",
    "case_number",
    "court",
    "filing_date",
    "violation_date",
    "violation_type",
    "jurisdiction",
    "facts",
    "attorney_name",
    "attorney_bar_number",
]

EXTRACTION_PROMPT = """\
You are a legal document parser. Extract the following fields from the court filing text below.
Return ONLY valid JSON — no markdown, no explanation, no extra text.

Fields to extract:
- plaintiff_name: full name of the plaintiff(s)
- defendant_name: full name of the defendant(s)
- case_number: the case/docket number
- court: full name of the court
- filing_date: date the motion was filed (format: YYYY-MM-DD if possible). Check page headers like "Filed MM/DD/YY".
- violation_date: date the alleged violation occurred (format: YYYY-MM-DD if possible)
- violation_type: type of legal violation or cause of action
- jurisdiction: jurisdiction (federal, state, county)
- facts: brief summary of the key facts (2-4 sentences)
- attorney_name: name of the attorney who signed the motion. Look at the END of the document for signature blocks with "/s/" followed by a name.
- attorney_bar_number: attorney's bar number. Look for "Bar #", "Bar No.", or similar near the signature block at the END of the document.

IMPORTANT: Attorney information is almost always at the VERY END of the document in the signature block. Read the entire text carefully, especially the last pages.

If a field truly cannot be determined from the text, use null (not an empty string).

Court filing text:
{text}
"""

MODEL = "claude-haiku-4-5-20251001"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".tiff", ".tif", ".bmp", ".heic"}
TEXT_EXTENSIONS = {".txt", ".text", ".csv", ".md", ".rtf"}


def extract_text_from_pdf(pdf_path: str) -> str:
    """Extract all text from a PDF file using pdfplumber."""
    pages_text = []
    with pdfplumber.open(pdf_path) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if text:
                pages_text.append(text)
    return "\n\n".join(pages_text)


def _parse_claude_json(raw_response: str) -> dict:
    """Parse JSON from Claude response, stripping markdown fences if present."""
    cleaned = raw_response.strip()
    if cleaned.startswith("```"):
        lines = cleaned.split("\n")
        lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned = "\n".join(lines)

    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse Claude response as JSON: {e}")
        print(f"[DEBUG] Raw response:\n{raw_response}")
        return {field: None for field in LEGAL_FIELDS}

    result = {}
    for field in LEGAL_FIELDS:
        value = data.get(field)
        if value == "" or value == "N/A" or value == "Unknown":
            value = None
        result[field] = value
    return result


def extract_fields_with_claude(text: str) -> dict:
    """Send extracted text to Claude and parse structured fields."""
    client = Anthropic()

    if len(text) > 100_000:
        text = text[:90_000] + "\n\n[...middle section truncated...]\n\n" + text[-10_000:]

    message = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": EXTRACTION_PROMPT.format(text=text)}],
    )
    return _parse_claude_json(message.content[0].text)


def extract_fields_from_image(file_path: str) -> dict:
    """Use Claude Vision to extract fields directly from an image."""
    client = Anthropic()
    path = Path(file_path)

    with open(path, "rb") as f:
        image_data = base64.standard_b64encode(f.read()).decode("utf-8")

    ext = path.suffix.lower()
    media_type_map = {
        ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
        ".png": "image/png", ".webp": "image/webp",
        ".gif": "image/gif", ".tiff": "image/tiff",
        ".tif": "image/tiff", ".bmp": "image/bmp",
        ".heic": "image/heic",
    }
    media_type = media_type_map.get(ext, "image/jpeg")

    prompt = EXTRACTION_PROMPT.replace(
        "Court filing text:\n{text}",
        "Extract the fields from the legal document shown in the image."
    )

    message = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        messages=[{
            "role": "user",
            "content": [
                {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": image_data}},
                {"type": "text", "text": prompt},
            ],
        }],
    )
    return _parse_claude_json(message.content[0].text)


def extract_fields_from_pdf_vision(pdf_path: str) -> dict:
    """Fallback: convert PDF pages to images and use Claude Vision (for scanned PDFs)."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        print("[ERROR] PyMuPDF not installed. Run: pip install PyMuPDF")
        return {field: None for field in LEGAL_FIELDS}

    client = Anthropic()
    doc = fitz.open(pdf_path)
    images = []
    for page_num in range(min(len(doc), 10)):  # max 10 pages
        pix = doc[page_num].get_pixmap(dpi=200)
        img_bytes = pix.tobytes("png")
        images.append(base64.standard_b64encode(img_bytes).decode("utf-8"))
    doc.close()

    prompt = EXTRACTION_PROMPT.replace(
        "Court filing text:\n{text}",
        "Extract the fields from this legal document (scanned pages shown as images)."
    )

    content = []
    for img_data in images:
        content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": img_data}})
    content.append({"type": "text", "text": prompt})

    message = client.messages.create(
        model=MODEL,
        max_tokens=1024,
        messages=[{"role": "user", "content": content}],
    )
    return _parse_claude_json(message.content[0].text)


def extract_from_file(file_path: str) -> dict:
    """Universal extraction: accepts PDF, images, or text files."""
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")

    ext = path.suffix.lower()
    print(f"[1/2] Processing: {path.name} ({ext})")

    # --- Images: use Claude Vision directly ---
    if ext in IMAGE_EXTENSIONS:
        print(f"[2/2] Sending image to Claude Vision ({MODEL})...")
        return extract_fields_from_image(file_path)

    # --- Text files: read and send to Claude ---
    if ext in TEXT_EXTENSIONS:
        text = path.read_text(encoding="utf-8", errors="replace")
        if not text.strip():
            print("[ERROR] File is empty")
            return {field: None for field in LEGAL_FIELDS}
        print(f"[1/2] Read {len(text):,} characters")
        print(f"[2/2] Sending to Claude ({MODEL})...")
        return extract_fields_with_claude(text)

    # --- PDF: try text extraction first, fall back to vision ---
    if ext == ".pdf":
        text = extract_text_from_pdf(file_path)
        if text.strip():
            print(f"[1/2] Extracted {len(text):,} characters (text-based PDF)")
            print(f"[2/2] Sending to Claude ({MODEL})...")
            return extract_fields_with_claude(text)
        else:
            print("[1/2] No text found — scanned PDF detected, using Vision...")
            return extract_fields_from_pdf_vision(file_path)

    # --- Fallback: try reading as text ---
    print(f"[INFO] Unknown extension '{ext}', trying as text...")
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
        if text.strip():
            return extract_fields_with_claude(text)
    except Exception:
        pass

    print(f"[ERROR] Cannot process file type: {ext}")
    return {field: None for field in LEGAL_FIELDS}


# Keep backward compatibility
def extract_from_pdf(pdf_path: str) -> dict:
    """Legacy function — now routes through extract_from_file."""
    return extract_from_file(pdf_path)


if __name__ == "__main__":
    # Use CLI argument or default to the first sample PDF
    if len(sys.argv) > 1:
        target = sys.argv[1]
    else:
        sample_dir = Path(__file__).parent / "sample_pdfs"
        pdfs = sorted(sample_dir.glob("*.pdf"))
        if not pdfs:
            print("No sample PDFs found in sample_pdfs/")
            sys.exit(1)
        target = str(pdfs[0])

    result = extract_from_pdf(target)

    print("\n" + "=" * 60)
    print("EXTRACTED FIELDS")
    print("=" * 60)
    for field, value in result.items():
        display = value if value is not None else "(not found)"
        # Truncate long values for display
        if isinstance(display, str) and len(display) > 120:
            display = display[:120] + "..."
        print(f"  {field:25s} {display}")
