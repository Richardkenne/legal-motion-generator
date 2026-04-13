"""
Legal Motion Generator - Streamlit UI
Upload a PDF, extract case fields, review/edit, generate a .docx motion.
"""

import os
import tempfile

from dotenv import load_dotenv
load_dotenv()

import streamlit as st

from extract import extract_from_file
from process import process_case
from generate import generate_motion

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Legal Motion Generator",
    page_icon=None,
    layout="centered",
)

st.title("Legal Motion Generator")
st.caption(
    "Upload case data (PDF, image, or text file), review extracted fields, "
    "and generate a professionally formatted legal motion (.docx)."
)

st.divider()

# ---------------------------------------------------------------------------
# Field definitions
# ---------------------------------------------------------------------------
FIELD_LABELS = {
    "plaintiff_name": "Plaintiff Name",
    "defendant_name": "Defendant Name",
    "case_number": "Case Number",
    "court": "Court",
    "filing_date": "Filing Date",
    "violation_date": "Violation Date",
    "violation_type": "Violation Type",
    "jurisdiction": "Jurisdiction",
    "facts": "Facts",
    "attorney_name": "Attorney Name",
    "attorney_bar_number": "Attorney Bar Number",
}

REQUIRED_FIELDS = [
    "plaintiff_name",
    "defendant_name",
    "case_number",
    "court",
    "violation_type",
    "facts",
]

# ---------------------------------------------------------------------------
# Session state initialization
# ---------------------------------------------------------------------------
if "extracted_fields" not in st.session_state:
    st.session_state.extracted_fields = None
if "generated_path" not in st.session_state:
    st.session_state.generated_path = None

# ---------------------------------------------------------------------------
# Step 1 -- Upload PDF
# ---------------------------------------------------------------------------
st.subheader("1. Upload Case Data")

uploaded_file = st.file_uploader(
    "Select a file containing case information (PDF, image, or text).",
    type=["pdf", "jpg", "jpeg", "png", "webp", "gif", "tiff", "tif", "bmp", "heic", "txt", "text", "csv", "md", "rtf"],
    label_visibility="collapsed",
)

# ---------------------------------------------------------------------------
# Step 2 -- Extract fields
# ---------------------------------------------------------------------------
if uploaded_file is not None:
    if st.button("Extract Fields", type="primary"):
        st.session_state.generated_path = None  # reset previous output
        with st.spinner("Extracting fields..."):
            try:
                suffix = "." + uploaded_file.name.rsplit(".", 1)[-1] if "." in uploaded_file.name else ".pdf"
                with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                    tmp.write(uploaded_file.getbuffer())
                    tmp_path = tmp.name
                fields = extract_from_file(tmp_path)
                if not fields or not isinstance(fields, dict):
                    st.error("Extraction returned no data. Please check the PDF.")
                else:
                    st.session_state.extracted_fields = fields
                    st.success("Fields extracted successfully.")
            except Exception as exc:
                st.error(f"PDF extraction failed: {exc}")
                st.session_state.extracted_fields = None

# ---------------------------------------------------------------------------
# Step 3 -- Review / edit fields
# ---------------------------------------------------------------------------
if st.session_state.extracted_fields is not None:
    st.divider()
    st.subheader("2. Review Extracted Fields")
    st.caption("Edit any field before generating the motion.")

    edited_fields: dict = {}

    # Two-column layout for short fields; full-width for facts
    col1, col2 = st.columns(2)
    left_keys = list(FIELD_LABELS.keys())[:len(FIELD_LABELS) // 2]
    right_keys = [k for k in FIELD_LABELS if k not in left_keys and k != "facts"]

    with col1:
        for key in left_keys:
            label = FIELD_LABELS[key]
            if key in REQUIRED_FIELDS:
                label += " *"
            edited_fields[key] = st.text_input(
                label,
                value=st.session_state.extracted_fields.get(key, ""),
                key=f"field_{key}",
            )

    with col2:
        for key in right_keys:
            label = FIELD_LABELS[key]
            if key in REQUIRED_FIELDS:
                label += " *"
            edited_fields[key] = st.text_input(
                label,
                value=st.session_state.extracted_fields.get(key, ""),
                key=f"field_{key}",
            )

    # Facts as a text area spanning full width
    facts_label = "Facts *"
    edited_fields["facts"] = st.text_area(
        facts_label,
        value=st.session_state.extracted_fields.get("facts", ""),
        height=200,
        key="field_facts",
    )

    # ------------------------------------------------------------------
    # Step 4 -- Generate motion
    # ------------------------------------------------------------------
    st.divider()
    st.subheader("3. Generate Motion")

    if st.button("Generate Motion", type="primary"):
        # Validate required fields
        missing = [
            FIELD_LABELS[f] for f in REQUIRED_FIELDS if not edited_fields.get(f, "").strip()
        ]
        if missing:
            st.error(f"Required fields are missing: {', '.join(missing)}")
        else:
            with st.spinner("Generating motion (this may take a moment)..."):
                try:
                    enriched = process_case(edited_fields)

                    output_dir = tempfile.mkdtemp()
                    output_path = os.path.join(output_dir, "motion.docx")
                    generate_motion(enriched, output_path)

                    st.session_state.generated_path = output_path
                    st.success("Motion generated successfully.")
                except Exception as exc:
                    st.error(f"Generation failed: {exc}")
                    st.session_state.generated_path = None

    # ------------------------------------------------------------------
    # Download button (persists after generation)
    # ------------------------------------------------------------------
    if st.session_state.generated_path and os.path.exists(st.session_state.generated_path):
        with open(st.session_state.generated_path, "rb") as f:
            file_bytes = f.read()

        case_number = edited_fields.get("case_number", "motion").strip() or "motion"
        filename = f"{case_number.replace(' ', '_')}_motion.docx"

        st.download_button(
            label="Download Motion (.docx)",
            data=file_bytes,
            file_name=filename,
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )
