# Project 4 Planning: Provenance Guard

## Project Overview

Provenance Guard is a text transparency system. A user submits a piece of text, the system runs two explainable detection signals, combines those signal outputs into a confidence score, returns a cautious transparency label, and saves an audit log of the result.

The system also supports an appeal workflow. If a creator believes the label is wrong, they can submit an appeal. The system updates the submission status, records the appeal in the audit log, and makes the appeal available for review.

This system does not prove whether text was written by AI. It only provides a signal-based estimate using simple, explainable heuristics.

---

## Detection Signals

The system uses two detection signals:

1. **Writing Rhythm Score**
2. **Vocabulary Variety Score**

Both signals output an **AI-likeness score between 0 and 1**.

* `0.0` means the signal sees very little AI-like evidence.
* `0.5` means the signal is mixed or inconclusive.
* `1.0` means the signal sees strong AI-like evidence.

The final confidence score is also a number from `0.0` to `1.0`, where higher means the text appears more AI-like according to the system.

---

### Signal 1: Writing Rhythm Score

**What it measures:**
Writing Rhythm Score measures how much sentence length varies across the submitted text. It looks at whether the writing has natural variation in sentence length or whether the sentences are very even and predictable.

**Why this may differ between human and AI writing:**
Human writing often has uneven rhythm. A person may write one short sentence, then a longer explanation, then another short sentence for emphasis. AI-generated writing can sometimes sound overly balanced, with sentences that are similar in length and structure.

**Implementation approach:**
The system splits the text into sentences and calculates:

* `sentence_count`
* `word_count`
* `average_sentence_length`
* `sentence_length_standard_deviation`
* `sentence_length_variation`

The sentence length variation is calculated as:

```text
sentence_length_variation = sentence_length_standard_deviation / average_sentence_length
```

Lower variation means the writing is more even, so the AI-likeness score goes up. Higher variation means the writing is less predictable, so the AI-likeness score goes down.

**Output format:**

```json
{
  "signal_name": "Writing Rhythm Score",
  "score": 0.72,
  "raw_features": {
    "sentence_count": 8,
    "word_count": 156,
    "average_sentence_length": 19.5,
    "sentence_length_standard_deviation": 4.2,
    "sentence_length_variation": 0.2154
  }
}
```

**Blind spots:**
This signal may handle some writing poorly. Academic, business, or formal writing by a human can have very consistent sentence structure. AI can also be prompted to write in a casual or uneven style. Very short text is hard to judge because there may not be enough sentences to measure rhythm fairly.

---

### Signal 2: Vocabulary Variety Score

**What it measures:**
Vocabulary Variety Score measures how varied the vocabulary is by calculating the type-token ratio. Type-token ratio means the number of unique words divided by the total number of words.

```text
type_token_ratio = unique_words / total_words
```

**Why this may differ between human and AI writing:**
AI-generated writing can sometimes reuse common phrases, safe wording, and generic vocabulary. This can create lower vocabulary variety. Human writing may include more varied word choices, more specific wording, or less predictable vocabulary.

**Implementation approach:**
The system tokenizes the text into words, lowercases the words, counts the total number of words, counts the number of unique words, and calculates the type-token ratio.

The raw type-token ratio is converted into an AI-likeness score using:

```text
vocabulary_variety_score = 1 - type_token_ratio
```

A lower type-token ratio means more repeated vocabulary, so the AI-likeness score becomes higher.

Example:

```text
total_words = 100
unique_words = 55
type_token_ratio = 0.55
vocabulary_variety_score = 1 - 0.55 = 0.45
```

**Output format:**

```json
{
  "signal_name": "Vocabulary Variety Score",
  "score": 0.45,
  "raw_features": {
    "word_count": 100,
    "unique_word_count": 55,
    "type_token_ratio": 0.55
  }
}
```

**Blind spots:**
This signal may handle some writing poorly. Technical writing may repeat required terms because the topic demands it. Poems, slogans, speeches, and persuasive writing may intentionally repeat words for effect. Very short text can also produce unstable type-token ratios because there are not enough words to measure vocabulary variety fairly.

---

## Combining Signals Into One Confidence Score

The final confidence score is an **AI-likeness confidence score** between `0.0` and `1.0`.

The system combines the two signals using a weighted average:

```text
base_score = (0.5 * writing_rhythm_score) + (0.5 * vocabulary_variety_score)
```

Both signals have equal weight because both are simple heuristics. Neither signal should dominate the decision.

---

### Text Length Reliability Adjustment

Short text has less evidence, so the system moves the score closer to `0.5`, which means uncertain.

```text
if word_count >= 150 and sentence_count >= 6:
    reliability = 1.0
elif word_count >= 75 and sentence_count >= 4:
    reliability = 0.75
elif word_count >= 40 and sentence_count >= 3:
    reliability = 0.50
else:
    reliability = 0.25
```

The adjusted score is:

```text
adjusted_score = 0.5 + ((base_score - 0.5) * reliability)
```

This prevents very short submissions from receiving overconfident labels.

---

### Signal Disagreement Adjustment

If the two signal scores strongly disagree, the system reduces confidence by moving the score closer to `0.5`.

```text
if abs(writing_rhythm_score - vocabulary_variety_score) > 0.35:
    adjusted_score = 0.5 + ((adjusted_score - 0.5) * 0.75)
```

This means disagreement does not erase the score, but it makes the final result more cautious.

---

## Uncertainty Representation

The confidence score represents how AI-like the submitted text appears according to the selected signals. It does not represent proof of authorship.

A confidence score of `0.6` means the system sees some AI-like evidence, but not enough for a strong label. In this system, `0.6` falls into the uncertain range. The label should tell the user that the result is mixed and should not be treated as proof.

---

### Score Thresholds

The system uses three score ranges:

| Score Range      | Label                     | Meaning                                                                                       |
| ---------------- | ------------------------- | --------------------------------------------------------------------------------------------- |
| `0.00` to `0.44` | Likely human-written      | The signals show more human-like evidence than AI-like evidence.                              |
| `0.45` to `0.74` | Uncertain / mixed signals | The signals are weak, mixed, text-length-limited, or not strong enough for a confident label. |
| `0.75` to `1.00` | Likely AI-generated       | The signals show strong AI-like evidence.                                                     |

The middle range is intentionally wide because AI-writing detection is uncertain and false positives can harm human writers.

---

## Transparency Label Design

The system will show one of three exact transparency label variants.

---

### Label Variant 1: High-Confidence AI Result

Use this when:

```text
confidence_score >= 0.75
```

Exact label text:

```text
Likely AI-generated — high confidence.

This text shows strong AI-like patterns based on the system's writing rhythm and vocabulary variety signals. The result is a signal-based assessment, not proof of authorship. If you believe this label is wrong, you may submit an appeal.
```

---

### Label Variant 2: High-Confidence Human Result

Use this when:

```text
confidence_score <= 0.44
```

Exact label text:

```text
Likely human-written — high confidence.

This text shows stronger human-like patterns, including less predictable writing rhythm and/or more varied vocabulary. The result is still based on heuristics, so it should not be treated as absolute proof.
```

---

### Label Variant 3: Uncertain Result

Use this when:

```text
0.45 <= confidence_score <= 0.74
```

Exact label text:

```text
Uncertain / mixed signals.

The system does not have enough evidence to label this text as likely AI-generated or likely human-written. The score may be affected by text length, genre, writing style, or mixed signal results. No authorship conclusion should be made from this label alone.
```

---

## Appeals Workflow

### Who can submit an appeal?

The creator or submitter of the text can submit an appeal. The system accepts a `creator_id` so the appeal can be connected to the person challenging the label.

---

### What information does the creator provide?

The creator provides:

```json
{
  "submission_id": "sub_123",
  "creator_id": "creator_456",
  "appeal_reason": "I wrote this myself. The repeated terms are required for the assignment."
}
```

Required fields:

* `submission_id`
* `creator_id`
* `appeal_reason`

Optional future fields could include:

* `assignment_prompt`
* `draft_notes`
* `supporting_context`
* `source_list`

---

### What does the system do when an appeal is received?

When the backend receives `POST /appeal`, the system will:

1. Validate that the `submission_id` exists.
2. Validate that `creator_id` is present.
3. Validate that `appeal_reason` is not empty.
4. Create an `appeal_id`.
5. Change the submission status from `classified` to `appeal_pending`.
6. Store the appeal reason.
7. Add an audit log event called `appeal_submitted`.
8. Return a response confirming that the appeal was received.

Example response:

```json
{
  "appeal_id": "appeal_789",
  "submission_id": "sub_123",
  "status": "appeal_pending",
  "message": "Appeal received and logged."
}
```

---

### What gets logged?

The audit log stores:

* `event_type`
* `appeal_id`
* `submission_id`
* `creator_id`
* `timestamp`
* `previous_status`
* `new_status`
* `appeal_reason`

Example audit event:

```json
{
  "event_type": "appeal_submitted",
  "appeal_id": "appeal_789",
  "submission_id": "sub_123",
  "creator_id": "creator_456",
  "timestamp": "2026-06-20T14:35:00Z",
  "previous_status": "classified",
  "new_status": "appeal_pending",
  "appeal_reason": "I wrote this myself. The repeated terms are required for the assignment."
}
```

---

### What would a human reviewer see?

A human reviewer opening the appeal queue would see:

* Appeal ID
* Submission ID
* Creator ID
* Original submitted text
* Original label
* Confidence score
* Writing Rhythm Score
* Vocabulary Variety Score
* Raw signal features
* Appeal reason
* Audit history
* Current status

The reviewer would need enough information to understand why the system created the label and why the creator believes the label may be wrong.

For this project, I will not build a full reviewer dashboard unless required. I will make sure the backend data structure supports review.

---

## Anticipated Edge Cases

### Edge Case 1: A poem with repeated words

A poem may intentionally repeat simple words, phrases, or sentence patterns for rhythm. The Vocabulary Variety Score may treat this repetition as AI-like, and the Writing Rhythm Score may also see the structure as predictable. This could cause the system to label a human-written poem as likely AI-generated.

---

### Edge Case 2: A short polished student paragraph

A student may write a short paragraph in a formal style with even sentence lengths. Because the text is short, there may not be enough evidence for the rhythm or vocabulary signals. The system should pull the score toward uncertain instead of making a strong AI-generated claim.

---

### Edge Case 3: Technical writing with repeated required vocabulary

Technical writing may repeat required terms because the topic demands it. For example, a paragraph about confidence scores, audit logs, and appeal statuses may repeat those same phrases many times. The Vocabulary Variety Score could treat this repetition as AI-like even though the repetition is necessary and human-written.

---

### Edge Case 4: AI text heavily edited by a human

A person may use AI to draft text and then heavily edit it by changing sentence rhythm and adding more varied vocabulary. The system may label the text as likely human-written because the final surface features look human-like. This is a limitation because the system only analyzes the submitted text, not the full writing process.

---

### Edge Case 5: Human writing by a non-native English speaker

A human writer who is still learning English may use simpler vocabulary, repeated phrases, or very even sentence structures. The system could mistake this for AI-like writing. This is one reason the uncertain range should be wide and the appeal workflow should be available.

---

## API Surface

### POST `/submit`

Purpose:
Accept a text submission, run both detection signals, calculate a confidence score, generate a transparency label, write to the audit log, and return the result.

Request body:

```json
{
  "text": "The submitted text goes here.",
  "creator_id": "optional_creator_id"
}
```

Response body:

```json
{
  "content_id": "sub_123",
  "submission_id": "sub_123",
  "attribution": "uncertain",
  "confidence": 0.62,
  "label": "Uncertain / mixed signals",
  "label_text": "Uncertain / mixed signals. The system does not have enough evidence to label this text as likely AI-generated or likely human-written.",
  "confidence_level": "uncertain",
  "explanation": "The system does not have enough evidence to label this text as likely AI-generated or likely human-written.",
  "appeal_available": true,
  "signals": {
    "writing_rhythm": {
      "signal_name": "Writing Rhythm Score",
      "score": 0.70,
      "raw_features": {
        "sentence_count": 6,
        "word_count": 120,
        "average_sentence_length": 20.0,
        "sentence_length_standard_deviation": 4.0,
        "sentence_length_variation": 0.2
      }
    },
    "vocabulary_variety": {
      "signal_name": "Vocabulary Variety Score",
      "score": 0.54,
      "raw_features": {
        "word_count": 120,
        "unique_word_count": 55,
        "type_token_ratio": 0.4583
      }
    }
  }
}
```

---

### POST `/appeal`

Purpose:
Allow a creator to appeal a transparency label.

Request body:

```json
{
  "submission_id": "sub_123",
  "creator_id": "creator_456",
  "appeal_reason": "I wrote this myself. The repeated terms are required technical vocabulary."
}
```

Response body:

```json
{
  "appeal_id": "appeal_789",
  "submission_id": "sub_123",
  "status": "appeal_pending",
  "message": "Appeal received and logged."
}
```

---

### GET `/log`

Purpose:
Return recent audit log entries.

Example response:

```json
[
  {
    "content_id": "sub_123",
    "submission_id": "sub_123",
    "creator_id": "creator_456",
    "timestamp": "2026-06-20T14:30:00Z",
    "attribution": "uncertain",
    "confidence": 0.62,
    "signal_1_score": 0.70,
    "signal_2_score": 0.54,
    "writing_rhythm_score": 0.70,
    "vocabulary_variety_score": 0.54,
    "label": "Uncertain / mixed signals",
    "status": "classified"
  }
]
```

---

## Architecture

### Submission Flow

```text
[User submits text in frontend form]
        |
        | raw text
        v
[POST /submit API endpoint]
        |
        | raw text + optional creator_id
        v
[API server validates request]
        |
        | validated text + submission_id
        v
[Text preprocessing component]
        |
        | cleaned text + sentence/word counts
        v
[Signal 1: Writing Rhythm Score]
        |
        | writing_rhythm_score
        v
[Confidence scoring component] <--- vocabulary_variety_score --- [Signal 2: Vocabulary Variety Score]
        |
        | combined confidence score
        v
[Transparency label generator]
        |
        | label text + explanation
        v
[Audit log component]
        |
        | saved audit event
        v
[Response returned to frontend]
        |
        | submission_id + label + confidence + explanation
        v
[User sees transparency label]
```

### Appeal Flow

```text
[Creator submits appeal in frontend]
        |
        | submission_id + creator_id + appeal_reason
        v
[POST /appeal API endpoint]
        |
        | appeal request
        v
[API server validates appeal]
        |
        | validated appeal
        v
[Appeal/status component]
        |
        | status update: appeal_pending
        v
[Audit log component]
        |
        | appeal event saved
        v
[Response returned to frontend]
        |
        | appeal_id + status + message
        v
[Creator sees appeal confirmation]
```

### Architecture Narrative

In the submission flow, the user submits raw text to `POST /submit`, the API validates it, preprocessing prepares the text, both detection signals produce scores, the confidence component combines them, the label generator creates a cautious transparency label, and the audit log stores the result before the frontend shows the user the label.

In the appeal flow, the creator submits `submission_id`, `creator_id`, and `appeal_reason` to `POST /appeal`. The system updates the submission status to `appeal_pending`, logs the appeal event, and returns a confirmation response.

This architecture is the reference design for Milestones 3 through 5.

---

## AI Tool Plan

### M3: Submission Endpoint + First Signal

**Spec sections I will provide to the AI tool:**

* Detection Signals
* Signal 1: Writing Rhythm Score
* API Surface for `POST /submit`
* Architecture section and diagram

**What I will ask it to generate:**

I will ask the AI tool to generate a Flask app skeleton with a `POST /submit` endpoint and a standalone `analyze_writing_rhythm(text)` function. The endpoint should validate that text exists, create a submission ID, call the first signal function, and return temporary JSON showing the Writing Rhythm Score.

**How I will verify the output:**

I will test `analyze_writing_rhythm(text)` directly before relying on the endpoint. I will use:

1. A uniform paragraph with sentences of similar length.
2. A natural paragraph with short and long sentences mixed together.
3. A very short text with only one or two sentences.

I will check that the function returns a dictionary with a score between `0.0` and `1.0`, includes raw features, and does not create overconfident results for very short text.

---

### M4: Second Signal + Confidence Scoring

**Spec sections I will provide to the AI tool:**

* Detection Signals
* Signal 2: Vocabulary Variety Score
* Combining Signals Into One Confidence Score
* Uncertainty Representation
* Architecture section and diagram

**What I will ask it to generate:**

I will ask the AI tool to generate a standalone `analyze_vocabulary_variety(text)` function and update `calculate_confidence_score(...)` so it combines Writing Rhythm Score and Vocabulary Variety Score. The confidence function should apply the weighted average, text length reliability adjustment, and signal disagreement adjustment described in this planning document.

**How I will verify the output:**

I will test the scoring logic with:

1. A generic polished paragraph with repeated wording.
2. A paragraph with more varied vocabulary.
3. A short paragraph that should be pulled toward uncertainty.
4. A mixed example where one signal is high and the other signal is low.

I will check that the system produces different scores for different text types and that the final confidence score maps into likely human, uncertain, and likely AI ranges.

---

### M5: Production Layer

**Spec sections I will provide to the AI tool:**

* Transparency Label Design
* Appeals Workflow
* API Surface
* Architecture section and diagram

**What I will ask it to generate:**

I will ask the AI tool to generate label generation logic, audit log updates, and the `POST /appeal` endpoint. The label generation function should return one of the three exact label variants defined in this planning document. The appeal endpoint should validate the request, create an appeal ID, update the submission status to `appeal_pending`, save an audit log event, and return a confirmation response.

**How I will verify the output:**

I will test that all three label variants are reachable by passing confidence scores from each range:

1. `0.30` should return the likely human-written label.
2. `0.60` should return the uncertain / mixed signals label.
3. `0.85` should return the likely AI-generated label.

I will also test that submitting an appeal changes the status from `classified` to `appeal_pending`, creates an appeal ID, and adds an `appeal_submitted` event to the audit log.

---

## Implementation Notes

The first version will keep submissions, appeals, and audit events simple. In-memory dictionaries and an append-only audit log file are enough for the project version.

The labels will be cautious by design. The system should never say that text was definitely written by AI. It should only say what the selected signals suggest.

The uncertain score range is intentionally wide to reduce false positives and avoid overconfident authorship claims.
