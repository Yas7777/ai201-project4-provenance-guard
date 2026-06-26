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

    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be a non-empty string")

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

# === Detection Signal 2:  Vocabulary Variety Score  (start) ===

def analyze_vocabulary_variety(text: str) -> dict[str, Any]:
    """Calculate vocabulary variety using type-token ratio.

    Lower type-token ratio means more repeated vocabulary, which increases
    the AI-likeness score.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("text must be a non-empty string")

    words = WORD_PATTERN.findall(text.casefold())
    word_count = len(words)

    if word_count == 0:
        raise ValueError("text must contain at least one word")

    unique_words = set(words)
    unique_word_count = len(unique_words)

    type_token_ratio = unique_word_count / word_count

    # AI-likeness score: lower vocabulary variety = higher score
    score = 1.0 - type_token_ratio
    score = round(max(0.0, min(1.0, score)), 4)

    return {
        "signal_name": "Vocabulary Variety Score",
        "score": score,
        "raw_features": {
            "word_count": word_count,
            "unique_word_count": unique_word_count,
            "type_token_ratio": round(type_token_ratio, 4),
        },
    }


def calculate_vocabulary_variety_score(text: str) -> float:
    """Return the Vocabulary Variety AI-likeness score from 0.0 to 1.0."""
    return analyze_vocabulary_variety(text)["score"]


# === Detection Signal 2:  Vocabulary Variety Score (end) ===

def calculate_confidence_score(
    writing_rhythm_score: float,
    vocabulary_variety_score: float,
    word_count: int,
    sentence_count: int,
) -> float:
    
    """Combine both signals using the exact reliability rules in planning.md."""
    for score in (writing_rhythm_score, vocabulary_variety_score):
        if not 0.0 <= score <= 1.0:
            raise ValueError("signal scores must be between 0.0 and 1.0")
    if word_count < 0 or sentence_count < 0:
        raise ValueError("word_count and sentence_count cannot be negative")

    base_score = (0.5 * writing_rhythm_score) + (0.5 * vocabulary_variety_score)

    if word_count >= 150 and sentence_count >= 6:
        reliability = 1.0
    elif word_count >= 75 and sentence_count >= 4:
        reliability = 0.75
    elif word_count >= 40 and sentence_count >= 3:
        reliability = 0.50
    else:
        reliability = 0.25

    adjusted_score = 0.5 + ((base_score - 0.5) * reliability)

    if abs(writing_rhythm_score - vocabulary_variety_score) > 0.35:
        adjusted_score = 0.5 + ((adjusted_score - 0.5) * 0.75)

    return round(max(0.0, min(1.0, adjusted_score)), 4)