"""
AI text generation for legal motions.

Takes extracted case fields and uses Claude Haiku to generate:
- Legal argumentation (2-3 paragraphs)
- Legal citations (with [VERIFY] flags for uncertain references)
- Relief requested (based on violation type)
"""

import json
import os

from anthropic import Anthropic

client = Anthropic()

MODEL = "claude-haiku-4-5-20251001"

SYSTEM_PROMPT = """You are a legal research assistant specializing in U.S. civil litigation.
Your role is to draft formal legal motion content based ONLY on the facts provided.

Rules:
- Use formal legal language appropriate for court filings
- Base arguments ONLY on the facts provided — never fabricate facts
- For legal citations: cite relevant statutes, rules, or case law
- If you are not fully certain a citation is accurate, flag it with [VERIFY: citation description]
- Never invent case names or statute numbers without flagging them
- Write in third person (e.g., "Plaintiff respectfully submits...")
- Be precise and concise — courts value brevity"""


def process_case(extracted_fields: dict) -> dict:
    """
    Enrich extracted case fields with AI-generated legal content.

    Args:
        extracted_fields: Dict with keys like plaintiff_name, defendant_name,
            case_number, court, filing_date, violation_date, violation_type,
            jurisdiction, facts, attorney_name, attorney_bar_number.

    Returns:
        The original dict enriched with argument_text, legal_citations,
        and relief_requested.
    """
    plaintiff = extracted_fields.get("plaintiff_name", "Plaintiff")
    defendant = extracted_fields.get("defendant_name", "Defendant")
    case_number = extracted_fields.get("case_number", "N/A")
    court = extracted_fields.get("court", "N/A")
    violation_type = extracted_fields.get("violation_type", "N/A")
    jurisdiction = extracted_fields.get("jurisdiction", "N/A")
    facts = extracted_fields.get("facts", "No facts provided.")

    user_prompt = f"""Based on the following case information, generate legal motion content.

CASE INFORMATION:
- Plaintiff: {plaintiff}
- Defendant: {defendant}
- Case Number: {case_number}
- Court: {court}
- Violation Type: {violation_type}
- Jurisdiction: {jurisdiction}

FACTS OF THE CASE:
{facts}

Generate the following in JSON format:

1. "argument_text": Write 2-3 paragraphs of formal legal argumentation supporting the motion. Base arguments strictly on the facts above. Reference applicable legal standards.

2. "legal_citations": A list of relevant legal citations (statutes, rules of civil procedure, case law). For each citation you are not fully confident about, append [VERIFY: brief description]. Format as a single string with citations separated by semicolons.

3. "relief_requested": A formal statement of what the plaintiff/movant requests from the court, based on the violation type "{violation_type}".

Return ONLY valid JSON with these three keys. No markdown, no code blocks."""

    response = client.messages.create(
        model=MODEL,
        max_tokens=2048,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": user_prompt}],
    )

    response_text = response.content[0].text.strip()

    # Parse JSON from response, handling potential markdown wrapping
    if response_text.startswith("```"):
        lines = response_text.split("\n")
        # Remove first and last lines (```json and ```)
        response_text = "\n".join(lines[1:-1])

    try:
        generated = json.loads(response_text)
    except json.JSONDecodeError:
        # Fallback: try to extract JSON from the response
        start = response_text.find("{")
        end = response_text.rfind("}") + 1
        if start != -1 and end > start:
            generated = json.loads(response_text[start:end])
        else:
            generated = {
                "argument_text": "[ERROR: Could not parse AI response. Raw output saved.]",
                "legal_citations": response_text,
                "relief_requested": "[ERROR: Generation failed]",
            }

    # Enrich the original dict
    result = dict(extracted_fields)
    result["argument_text"] = generated.get("argument_text", "")
    result["legal_citations"] = generated.get("legal_citations", "")
    result["relief_requested"] = generated.get("relief_requested", "")

    return result


if __name__ == "__main__":
    # Sample data for testing
    sample_fields = {
        "plaintiff_name": "John Smith",
        "defendant_name": "ABC Corporation",
        "case_number": "2024-CV-001234",
        "court": "United States District Court for the Southern District of New York",
        "filing_date": "2024-03-15",
        "violation_date": "2023-11-20",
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
    }

    print("Processing case with Claude Haiku...\n")
    result = process_case(sample_fields)

    print("=" * 70)
    print("ARGUMENT TEXT:")
    print("=" * 70)
    print(result["argument_text"])
    print()
    print("=" * 70)
    print("LEGAL CITATIONS:")
    print("=" * 70)
    print(result["legal_citations"])
    print()
    print("=" * 70)
    print("RELIEF REQUESTED:")
    print("=" * 70)
    print(result["relief_requested"])
