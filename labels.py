from typing import Any


def generate_transparency_label(confidence_score: float) -> dict[str, Any]:
    """Return the exact planning.md transparency variant for a score."""
    if not isinstance(confidence_score, (int, float)):
        raise ValueError("confidence_score must be a number from 0.0 to 1.0")
    if not 0.0 <= confidence_score <= 1.0:
        raise ValueError("confidence_score must be between 0.0 and 1.0")

    if confidence_score <= 0.44:
        label = "Likely human-written"
        confidence_level = "high"
        explanation = (
            "This text shows stronger human-like patterns, including less "
            "predictable writing rhythm and/or concrete details tied to a specific "
            "context. The result is still based on heuristics, so it should not be "
            "treated as absolute proof."
        )
        label_text = f"Likely human-written — high confidence.\n\n{explanation}"
    elif confidence_score >= 0.75:
        label = "Likely AI-generated"
        confidence_level = "high"
        explanation = (
            "This text shows strong AI-like patterns based on the system's writing "
            "rhythm and specific detail signals. The result is a signal-based "
            "assessment, not proof of authorship. If you believe this label is "
            "wrong, you may submit an appeal."
        )
        label_text = f"Likely AI-generated — high confidence.\n\n{explanation}"
    else:
        label = "Uncertain / mixed signals"
        confidence_level = "uncertain"
        explanation = (
            "The system does not have enough evidence to label this text as likely "
            "AI-generated or likely human-written. The score may be affected by "
            "text length, genre, writing style, or mixed signal results. No "
            "authorship conclusion should be made from this label alone."
        )
        label_text = f"Uncertain / mixed signals.\n\n{explanation}"

    return {
        "label": label,
        "label_text": label_text,
        "confidence_level": confidence_level,
        "explanation": explanation,
        "appeal_available": True,
    }
