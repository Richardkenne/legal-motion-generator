"""
Document generation for legal motions.

Creates a .docx template with proper legal formatting and renders it
with case data using docxtpl (Jinja2 templating for Word documents).
"""

import os
from datetime import datetime

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from docxtpl import DocxTemplate


TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "template.docx")


def _set_cell_border(cell, **kwargs):
    """Set cell border properties (used for caption table)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tc = cell._tc
    tcPr = tc.get_or_add_tcPr()
    tcBorders = OxmlElement("w:tcBorders")
    for edge in ("start", "top", "end", "bottom", "insideH", "insideV"):
        if edge in kwargs:
            element = OxmlElement(f"w:{edge}")
            for attr, val in kwargs[edge].items():
                element.set(qn(f"w:{attr}"), str(val))
            tcBorders.append(element)
    tcPr.append(tcBorders)


def create_template(output_path: str | None = None) -> str:
    """
    Programmatically create a legal motion .docx template with Jinja2 variables.

    The template uses docxtpl syntax ({{ variable }}) and includes:
    - Court header
    - Case caption with parties
    - Motion title
    - Statement of Facts
    - Argument section
    - Relief Requested
    - Signature block

    Args:
        output_path: Where to save the template. Defaults to TEMPLATE_PATH.

    Returns:
        The path to the created template file.
    """
    if output_path is None:
        output_path = TEMPLATE_PATH

    doc = Document()

    # -- Page setup: 1-inch margins --
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    # -- Define styles --
    style = doc.styles["Normal"]
    font = style.font
    font.name = "Times New Roman"
    font.size = Pt(12)
    paragraph_format = style.paragraph_format
    paragraph_format.space_after = Pt(0)
    paragraph_format.space_before = Pt(0)
    paragraph_format.line_spacing = 2.0  # double-spaced

    # -- Court header --
    court_heading = doc.add_paragraph()
    court_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = court_heading.add_run("IN THE {{ court }}")
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = "Times New Roman"

    doc.add_paragraph()  # spacer

    # -- Case caption (table-based for the vertical line) --
    table = doc.add_table(rows=1, cols=3)
    table.autofit = True

    # Left cell: parties
    left_cell = table.cell(0, 0)
    left_cell.width = Inches(3)
    p = left_cell.paragraphs[0]
    p.text = ""
    run = p.add_run("{{ plaintiff_name }},")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    p2 = left_cell.add_paragraph()
    run = p2.add_run("        Plaintiff,")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    p3 = left_cell.add_paragraph()
    run = p3.add_run("    v.")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    p4 = left_cell.add_paragraph()
    run = p4.add_run("{{ defendant_name }},")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    p5 = left_cell.add_paragraph()
    run = p5.add_run("        Defendant.")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    # Set left border on middle cell to create the vertical bar
    mid_cell = table.cell(0, 1)
    mid_cell.width = Inches(0.3)
    mid_cell.paragraphs[0].text = ""
    _set_cell_border(
        mid_cell,
        start={"sz": "12", "val": "single", "color": "000000"},
    )

    # Right cell: case number
    right_cell = table.cell(0, 2)
    right_cell.width = Inches(3)
    p = right_cell.paragraphs[0]
    p.text = ""
    run = p.add_run("Case No. {{ case_number }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    # Remove table borders (we only want the vertical bar)
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    tbl = table._tbl
    tblPr = tbl.tblPr if tbl.tblPr is not None else OxmlElement("w:tblPr")
    borders = OxmlElement("w:tblBorders")
    for border_name in ("top", "left", "bottom", "right", "insideH", "insideV"):
        border = OxmlElement(f"w:{border_name}")
        border.set(qn("w:val"), "none")
        border.set(qn("w:sz"), "0")
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), "auto")
        borders.append(border)
    tblPr.append(borders)

    doc.add_paragraph()  # spacer

    # -- Motion title --
    motion_title = doc.add_paragraph()
    motion_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = motion_title.add_run("MOTION TO {{ motion_type }}")
    run.bold = True
    run.font.size = Pt(14)
    run.font.name = "Times New Roman"
    run.underline = True

    doc.add_paragraph()  # spacer

    # -- Introduction --
    intro = doc.add_paragraph()
    run = intro.add_run(
        "COMES NOW {{ plaintiff_name }}, by and through undersigned counsel, "
        "and respectfully moves this Honorable Court for an order "
        "{{ relief_requested_short }}. In support thereof, "
        "{{ plaintiff_name }} states as follows:"
    )
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.add_paragraph()  # spacer

    # -- Statement of Facts --
    facts_heading = doc.add_paragraph()
    facts_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = facts_heading.add_run("STATEMENT OF FACTS")
    run.bold = True
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    run.underline = True

    doc.add_paragraph()  # spacer

    facts_body = doc.add_paragraph()
    run = facts_body.add_run("{{ facts }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.add_paragraph()  # spacer

    # -- Argument --
    arg_heading = doc.add_paragraph()
    arg_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = arg_heading.add_run("ARGUMENT")
    run.bold = True
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    run.underline = True

    doc.add_paragraph()  # spacer

    arg_body = doc.add_paragraph()
    run = arg_body.add_run("{{ argument_text }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.add_paragraph()  # spacer

    # -- Legal Citations --
    cit_heading = doc.add_paragraph()
    cit_heading.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = cit_heading.add_run("Authorities Cited:")
    run.bold = True
    run.italic = True
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"

    cit_body = doc.add_paragraph()
    run = cit_body.add_run("{{ legal_citations }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.add_paragraph()  # spacer

    # -- Relief Requested --
    relief_heading = doc.add_paragraph()
    relief_heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = relief_heading.add_run("RELIEF REQUESTED")
    run.bold = True
    run.font.size = Pt(12)
    run.font.name = "Times New Roman"
    run.underline = True

    doc.add_paragraph()  # spacer

    relief_body = doc.add_paragraph()
    run = relief_body.add_run("{{ relief_requested }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.add_paragraph()  # spacer

    # -- Signature block --
    sig_line = doc.add_paragraph()
    sig_line.alignment = WD_ALIGN_PARAGRAPH.LEFT
    run = sig_line.add_run("Respectfully submitted,")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.add_paragraph()  # space for signature
    doc.add_paragraph()

    atty_block = doc.add_paragraph()
    run = atty_block.add_run("____________________________")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    atty_name = doc.add_paragraph()
    run = atty_name.add_run("{{ attorney_name }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    atty_bar = doc.add_paragraph()
    run = atty_bar.add_run("Bar No. {{ attorney_bar_number }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    atty_counsel = doc.add_paragraph()
    run = atty_counsel.add_run("Attorney for {{ plaintiff_name }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    date_line = doc.add_paragraph()
    run = date_line.add_run("Date: {{ filing_date }}")
    run.font.name = "Times New Roman"
    run.font.size = Pt(12)

    doc.save(output_path)
    return output_path


def generate_motion(data: dict, output_path: str) -> str:
    """
    Render a legal motion .docx from template and case data.

    Args:
        data: Dict containing all case fields (extracted + AI-generated).
            Expected keys: plaintiff_name, defendant_name, case_number, court,
            filing_date, violation_date, violation_type, jurisdiction, facts,
            attorney_name, attorney_bar_number, argument_text, legal_citations,
            relief_requested.
        output_path: Path for the generated .docx file.

    Returns:
        The output_path of the generated document.
    """
    # Ensure template exists
    if not os.path.exists(TEMPLATE_PATH):
        create_template()

    # Derive motion_type from violation_type
    violation = data.get("violation_type", "").lower()
    motion_type_map = {
        "breach of contract": "ENFORCE CONTRACT AND AWARD DAMAGES",
        "negligence": "AWARD DAMAGES FOR NEGLIGENCE",
        "fraud": "DISMISS AND AWARD DAMAGES FOR FRAUD",
        "discrimination": "REMEDY DISCRIMINATION",
        "wrongful termination": "REMEDY WRONGFUL TERMINATION",
        "personal injury": "AWARD DAMAGES FOR PERSONAL INJURY",
    }
    motion_type = motion_type_map.get(violation, f"REMEDY {data.get('violation_type', 'VIOLATION').upper()}")

    # Build a short version of relief for the introduction
    relief_short = data.get("relief_requested", "grant the relief requested herein")
    # Truncate to first sentence if very long
    if len(relief_short) > 200:
        first_period = relief_short.find(".", 0, 200)
        if first_period > 0:
            relief_short = relief_short[: first_period + 1]

    # Prepare template context
    context = {
        "plaintiff_name": data.get("plaintiff_name", ""),
        "defendant_name": data.get("defendant_name", ""),
        "case_number": data.get("case_number", ""),
        "court": data.get("court", "").upper(),
        "filing_date": data.get("filing_date", datetime.now().strftime("%B %d, %Y")),
        "violation_date": data.get("violation_date", ""),
        "violation_type": data.get("violation_type", ""),
        "jurisdiction": data.get("jurisdiction", ""),
        "facts": data.get("facts", ""),
        "attorney_name": data.get("attorney_name", ""),
        "attorney_bar_number": data.get("attorney_bar_number", ""),
        "argument_text": data.get("argument_text", ""),
        "legal_citations": data.get("legal_citations", ""),
        "relief_requested": data.get("relief_requested", ""),
        "motion_type": motion_type,
        "relief_requested_short": relief_short,
    }

    # Render template
    tpl = DocxTemplate(TEMPLATE_PATH)
    tpl.render(context)
    tpl.save(output_path)

    return output_path


if __name__ == "__main__":
    # Step 1: Create the template
    print("Creating template.docx...")
    template_path = create_template()
    print(f"Template created at: {template_path}")

    # Step 2: Generate a sample motion
    sample_data = {
        "plaintiff_name": "John Smith",
        "defendant_name": "ABC Corporation",
        "case_number": "2024-CV-001234",
        "court": "United States District Court for the Southern District of New York",
        "filing_date": "March 15, 2024",
        "violation_date": "November 20, 2023",
        "violation_type": "Breach of Contract",
        "jurisdiction": "Federal",
        "facts": (
            "On November 20, 2023, Defendant ABC Corporation failed to deliver "
            "the contracted goods worth $150,000 as specified in the Purchase Agreement "
            "dated June 1, 2023. Despite multiple written demands sent on December 5, 2023, "
            "January 10, 2024, and February 15, 2024, Defendant has neither delivered the goods "
            "nor refunded the advance payment of $75,000. The Purchase Agreement contains a "
            "30-day cure period which expired on December 20, 2023, without any action by Defendant."
        ),
        "attorney_name": "Jane Doe",
        "attorney_bar_number": "NY-987654",
        "argument_text": (
            "Plaintiff John Smith respectfully submits that Defendant ABC Corporation "
            "has materially breached the Purchase Agreement dated June 1, 2023, by failing "
            "to deliver the contracted goods within the agreed-upon timeframe. The undisputed "
            "facts establish that Defendant received an advance payment of $75,000 and failed "
            "to perform its contractual obligations despite the expiration of the 30-day cure period.\n\n"
            "Under well-established principles of contract law, a material breach by one party "
            "excuses the non-breaching party from further performance and entitles them to seek "
            "damages. The Defendant's failure to deliver goods worth $150,000, combined with its "
            "retention of the $75,000 advance payment, constitutes a clear and material breach "
            "that has caused direct financial harm to the Plaintiff.\n\n"
            "Furthermore, Plaintiff made three separate written demands for performance, each "
            "of which went unanswered by Defendant. This pattern of non-responsiveness "
            "demonstrates Defendant's willful disregard for its contractual obligations and "
            "supports an award of consequential damages in addition to direct damages."
        ),
        "legal_citations": (
            "U.C.C. Section 2-711 (Buyer's Remedies for Breach); "
            "U.C.C. Section 2-713 (Buyer's Damages for Non-Delivery); "
            "Hadley v. Baxendale, 9 Ex. 341 (1854) [VERIFY: exact citation]; "
            "N.Y. U.C.C. Law Section 2-711 [VERIFY: state-specific applicability]; "
            "Fed. R. Civ. P. 12(b)(6)"
        ),
        "relief_requested": (
            "WHEREFORE, Plaintiff John Smith respectfully requests that this Court "
            "enter an order: (1) finding that Defendant ABC Corporation materially breached "
            "the Purchase Agreement dated June 1, 2023; (2) awarding Plaintiff compensatory "
            "damages in the amount of $150,000 for the undelivered goods; (3) awarding "
            "Plaintiff restitution of the $75,000 advance payment; (4) awarding Plaintiff "
            "consequential damages, pre-judgment interest, and costs of suit; and (5) granting "
            "such other and further relief as the Court deems just and proper."
        ),
    }

    output_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
    os.makedirs(output_dir, exist_ok=True)
    output_file = os.path.join(output_dir, "sample_motion.docx")

    print(f"\nGenerating motion document...")
    result_path = generate_motion(sample_data, output_file)
    print(f"Motion generated at: {result_path}")
