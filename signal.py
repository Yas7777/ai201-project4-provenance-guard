import re
import statistics
from typing import Any

WORD_PATTERN = re.compile(r"\b[\w'-]+\b", re.UNICODE)
SENTENCE_PATTERN = re.compile(r"[^.!?]+(?:[.!?]+|$)")
NUMBER_PATTERN = re.compile(r"\b\d+(?:[.,]\d+)?%?\b")
CAPITALIZED_WORD_PATTERN = re.compile(r"\b[A-Z][a-z]+\b")

FIRST_PERSON_WORDS = {"i", "me", "my", "mine", "we", "us", "our", "ours"}
DATE_AND_TIME_WORDS = {
    "january", "february", "march", "april", "may", "june", "july",
    "august", "september", "october", "november", "december",
    "monday", "tuesday", "wednesday", "thursday", "friday", "saturday",
    "sunday", "today", "yesterday", "tomorrow", "morning", "afternoon",
    "evening", "night", "week", "month", "year", "hour", "hours",
}
EXAMPLE_PHRASES = ("for example", "for instance", "such as", "in my case")


# Detection Signal 1 : Writing Rhythm Analysis
def analyze_writing_rhythm(text: str) -> dict[str, Any]:
    """Analyzes the rhythm of the writing by looking at sentence lengths and punctuation patterns."""

    sentence_lengths = [
        len(WORD_PATTERN.findall(sentence))
        for sentence in SENTENCE_PATTERN.findall(text.strip())
    ]
    sentence_lengths = [length for length in sentence_lengths if length]
    sentence_count = len(sentence_lengths)
    word_count = sum(sentence_lengths)

    if sentence_count:
        average = statistics.mean(sentence_lengths)
        standard_deviation = statistics.pstdev(sentence_lengths)
        variation = standard_deviation / average if average else 0.0
    else:
        average = 0.0
        standard_deviation = 0.0
        variation = 0.0

    # Coefficients <= .15 are treated as very even; >= .60 as very varied.
    normalized_variation = max(0.0, min(1.0, (variation - 0.15) / 0.45))
    raw_score = 1.0 - normalized_variation

    if sentence_count >= 6:
        reliability = 1.0
    elif sentence_count >= 3:
        reliability = 0.5
    else:
        reliability = 0.0

    score = 0.5 + ((raw_score - 0.5) * reliability)
    score = round(max(0.0, min(1.0, score)), 4)

    return {
        "signal_name": "Writing Rhythm Score",
        "score": score,
        "raw_features": {
            "sentence_count": sentence_count,
            "word_count": word_count,
            "average_sentence_length": round(average, 4),
            "sentence_length_standard_deviation": round(standard_deviation, 4),
            "sentence_length_variation": round(variation, 4),
        }
    }


def calculate_writing_rhythm_score(text: str) -> float:
    """Return the Writing Rhythm AI-likeness score from 0.0 to 1.0."""
    return analyze_writing_rhythm(text)["score"]

# === Detection Signal 1: Writing Rhythm Score (end) ===

