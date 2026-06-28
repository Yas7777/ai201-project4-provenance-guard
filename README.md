# Provenance Guard

Provenance Guard is a Flask API that accepts a text submission, runs two explainable detection signals, combines them into a cautious confidence score, returns a transparency label, and writes structured audit events.

## API Endpoints

### `POST /submit`

Submits text for review.

Example request:

```json
{
  "text": "The system evaluates the text and records the score.",
  "creator_id": "demo-user"
}
```

Example response:

```json
{
  "content_id": "e25cf6d5-2cb6-43c8-9a28-3f28a00466a1",
  "submission_id": "e25cf6d5-2cb6-43c8-9a28-3f28a00466a1",
  "attribution": "likely_ai",
  "confidence": 0.8568,
  "label": "Likely AI-generated",
  "label_text": "Likely AI-generated — high confidence.\n\nThis text shows strong AI-like patterns based on the system's writing rhythm and vocabulary variety signals. The result is a signal-based assessment, not proof of authorship. If you believe this label is wrong, you may submit an appeal.",
  "confidence_level": "high",
  "appeal_available": true,
  "signals": {
    "writing_rhythm": {
      "signal_name": "Writing Rhythm Score",
      "score": 1.0
    },
    "vocabulary_variety": {
      "signal_name": "Vocabulary Variety Score",
      "score": 0.9514
    }
  }
}
```

### `POST /appeal`

Submits creator reasoning for a disputed result.

Example request:

```json
{
  "content_id": "cd71aa5d-a3ae-4ea9-b4d5-8ec1ab6af71b",
  "creator_reasoning": "I wrote this myself from personal experience."
}
```

Example response:

```json
{
  "appeal_id": "460991f3-39a5-456f-99bb-0fd80e9361ad",
  "content_id": "cd71aa5d-a3ae-4ea9-b4d5-8ec1ab6af71b",
  "submission_id": "cd71aa5d-a3ae-4ea9-b4d5-8ec1ab6af71b",
  "status": "under_review",
  "message": "Appeal received and logged."
}
```

### `GET /log`

Returns recent structured audit entries as JSON:

```json
{
  "entries": []
}
```

## Detection Signals

I chose simple stylometric signals because the project is about explainable transparency, not proving authorship. Both signals can be shown to a user or reviewer in plain language: sentence rhythm and vocabulary variety. That makes the result easier to inspect than a black-box model score.

### Signal 1: Writing Rhythm Score

Writing Rhythm Score measures how much sentence length varies across the submitted text. It calculates sentence count, word count, average sentence length, sentence length standard deviation, and sentence length variation.

Even, predictable sentence lengths increase the AI-likeness score. More irregular sentence rhythm lowers it.

Reasoning: AI-generated paragraphs often have smooth, balanced sentence structure, while casual human writing often mixes short fragments with longer explanations. This signal is not meant to be decisive by itself; it is one piece of evidence.

What it misses: formal human writing can have even sentence structure, and AI text can be prompted to sound more irregular. Very short text may not have enough sentences for a stable rhythm score.

### Signal 2: Vocabulary Variety Score

Vocabulary Variety Score measures type-token ratio:

```text
type_token_ratio = unique_words / total_words
vocabulary_variety_score = 1 - type_token_ratio
```

Lower vocabulary variety means more repeated words, so the AI-likeness score increases. Higher vocabulary variety lowers the score.

Reasoning: some AI-generated writing repeats safe wording and common transitions. Type-token ratio is easy to calculate and audit, which makes it useful for a student-facing transparency system. I kept this signal intentionally narrow instead of adding unrelated lexical features so the implementation matches the planning document.

What it misses: poems, slogans, technical writing, and assignments with repeated required terms may repeat words for valid human reasons. Short polished text can also have a high type-token ratio, which can make AI-written text appear more human-like to this signal.

## Confidence Scoring

Both signals return an AI-likeness score from `0.0` to `1.0`. The system combines them with equal weight:

```text
base_score = (0.5 * writing_rhythm_score) + (0.5 * vocabulary_variety_score)
```

The score is then adjusted toward `0.5` for shorter text because short submissions provide less evidence. If the two signals strongly disagree, the score is also moved closer to `0.5` to represent uncertainty.

Reasoning: I used equal weights because both signals are simple heuristics with known blind spots. The length adjustment prevents very short submissions from getting an overconfident label. The disagreement adjustment makes the system more cautious when one signal looks AI-like and the other looks human-like.

Thresholds:

| Confidence score | Label |
| --- | --- |
| `0.00` to `0.44` | Likely human-written |
| `0.45` to `0.74` | Uncertain / mixed signals |
| `0.75` to `1.00` | Likely AI-generated |

Validation examples:

| Test case | Confidence | Label |
| --- | ---: | --- |
| Casual human-like paragraph | `0.3448` | Likely human-written |
| Formal borderline paragraph | `0.4662` | Uncertain / mixed signals |
| Repeated, even AI-like paragraph | `0.8568` | Likely AI-generated |

These examples show that the score is not constant: a casual human-like paragraph produced a lower-confidence human result, while a repeated and rhythmically even paragraph produced a high-confidence AI-like result.

If I were deploying this for real, I would add calibration using a labeled validation set, store reviewer outcomes from appeals, and report uncertainty more prominently. I would also avoid using these heuristic scores as enforcement decisions; they should trigger review or transparency, not punishment.

## Transparency Labels

The API returns one of these plain-language label variants.

| Score range | Label text |
| --- | --- |
| `confidence_score >= 0.75` | "Likely AI-generated — high confidence. This text shows strong AI-like patterns based on the system's writing rhythm and vocabulary variety signals. The result is a signal-based assessment, not proof of authorship. If you believe this label is wrong, you may submit an appeal." |
| `confidence_score <= 0.44` | "Likely human-written — high confidence. This text shows stronger human-like patterns, including less predictable writing rhythm and/or more varied vocabulary. The result is still based on heuristics, so it should not be treated as absolute proof." |
| `0.45 <= confidence_score <= 0.74` | "Uncertain / mixed signals. The system does not have enough evidence to label this text as likely AI-generated or likely human-written. The score may be affected by text length, genre, writing style, or mixed signal results. No authorship conclusion should be made from this label alone." |

These labels intentionally avoid saying the system proved authorship. They describe what the signals suggest.

## Appeals Workflow

Appeals are submitted with `content_id` and `creator_reasoning`. The app updates the submission status to `under_review` and writes an `appeal_submitted` event to the audit log.

Example appeal audit entry:

```json
{
  "event_type": "appeal_submitted",
  "appeal_id": "460991f3-39a5-456f-99bb-0fd80e9361ad",
  "content_id": "cd71aa5d-a3ae-4ea9-b4d5-8ec1ab6af71b",
  "creator_id": "human-demo",
  "status": "under_review",
  "appeal_filed": true,
  "appeal_reasoning": "I wrote this myself from personal experience."
}
```

## Rate Limiting

`POST /submit` is limited to:

```text
10 per minute;100 per day
```

Reasoning: a writer may submit several drafts while testing revisions, so the minute limit allows normal manual use. A script sending more than 10 submissions per minute is more likely to be abuse/accidental flooding. The daily limit keeps the demo from being overwhelmed while still allowing repeated testing.

A local burst of 12 `POST /submit` requests returned:

```text
201
201
201
201
201
201
201
201
201
201
429
429
```

## Audit Log

The audit log is structured JSON Lines, not unformatted console output. It includes classification and appeal events.

Classification entries include:

```text
timestamp, content_id, creator_id, attribution, confidence,
signal_1_score, signal_2_score, writing_rhythm_score,
vocabulary_variety_score, label, status, appeal_filed
```

The current demo log contains at least three classification entries and one appeal entry. Example entries:

```json
{"event_type":"classification","content_id":"cd71aa5d-a3ae-4ea9-b4d5-8ec1ab6af71b","creator_id":"human-demo","timestamp":"2026-06-26T02:52:06.428Z","attribution":"likely_human","confidence":0.3448,"signal_1_score":0.2544,"signal_2_score":0.125,"status":"classified","appeal_filed":false}
{"event_type":"classification","content_id":"e25cf6d5-2cb6-43c8-9a28-3f28a00466a1","creator_id":"ai-demo","timestamp":"2026-06-26T02:52:06.430Z","attribution":"likely_ai","confidence":0.8568,"signal_1_score":1.0,"signal_2_score":0.9514,"status":"classified","appeal_filed":false}
{"event_type":"appeal_submitted","content_id":"cd71aa5d-a3ae-4ea9-b4d5-8ec1ab6af71b","creator_id":"human-demo","timestamp":"2026-06-26T02:52:06.431Z","attribution":"likely_human","confidence":0.3448,"status":"under_review","appeal_filed":true,"appeal_reasoning":"I wrote this myself from personal experience."}
{"event_type":"classification","content_id":"ad21f546-7769-474e-a7d5-6ef42052f261","creator_id":"uncertain-demo","timestamp":"2026-06-26T02:52:06.430Z","attribution":"uncertain","confidence":0.4662,"signal_1_score":0.5,"signal_2_score":0.1395,"status":"classified","appeal_filed":false}


```

## Known Limitations

Poems and slogans may be misclassified because they often repeat words intentionally. The Vocabulary Variety Score may treat that repetition as AI-like, and the Writing Rhythm Score may also see repeated line or sentence patterns as overly predictable.

Technical writing may also be misclassified because it repeats required vocabulary. For example, a paragraph about confidence scores, audit logs, and appeals may repeat those terms because the topic requires them, not because the writing is AI-generated.

Short polished paragraphs are another weak spot. A short AI-generated paragraph may have high vocabulary variety, which lowers the Vocabulary Variety Score even if the text feels AI-like to a reader.

## Spec Reflection

The spec helped me guide the implementation by making the data and definitions clear before coding. `planning.md` defined the two signals, their output shape, the equal-weight scoring formula, the uncertainty thresholds, the three label variants, and the audit log. That made it very easy and clear to check whether each endpoint was returning the right kind of information.

The implementation follows `planning.md`: it uses Writing Rhythm Score, Vocabulary Variety Score, equal weighting, text-length reliability adjustment, disagreement adjustment, three transparency label ranges, structured audit logging, and an appeal flow.

One place the implementation diverged from the plan was reliability dampening for the Writing Rhythm Score. planning.md described a single reliability adjustment applied at the confidence scoring stage. In the implementation, a second adjustment was added inside analyze_writing_rhythm itself, based on sentence count alone, pulling very short submissions toward 0.5 before they reach the confidence function. The plan's adjustment still runs after, so short text gets dampened twice. The reason was practical: during testing, a one- or two-sentence submission produced a rhythm score of 0.0 or 1.0 with no moderation, which felt overconfident as a signal input even before combining.

The implementation also diverged from the plan was the appeal request field names. planning.md specified the appeal endpoint would accept submission_id, creator_id, and appeal_reason. In the implementation, those became content_id and creator_reasoning — the ID field was renamed to match the submission response format the rest of the API already used, and the reasoning field was renamed to better describe what a creator is actually submitting. The change was small but intentional: content_id is what the /submit endpoint returns to the user, so requiring submission_id in the appeal would have meant the caller needed to track a different field name for the same value. Aligning the field names was important.


## AI Usage

### Instance 1: Flask submission endpoint and first signal implentation

I used ChatGPT to use the planning md Detection Signals section, Signal 1: Writing Rhythm Score, the `POST /submit` API surface, and the submission-flow architecture diagram to propose a Flask skeleton and first signal implementation.

The useful output was the route structure and the standalone rhythm-score function shape. I revised the output to match the project: the signal returns an AI-likeness score from `0.0` to `1.0`, and the endpoint returns `content_id`, attribution, confidence, label text, and signal details.

### Instance 2: Second signal and confidence scoring

I used ChatGPT to use Signal 2: Vocabulary Variety Score, Combining Signals Into One Confidence Score, Uncertainty Representation, and the architecture diagram to propose the second signal and scoring function.

The useful output was the separation between raw features and final signal score. I kept the theory exactly as specified in the plan: `type_token_ratio = unique_words / total_words` and `vocabulary_variety_score = 1 - type_token_ratio`. I revised the output. so that unrelated lexical features would not be added to the signal to stray away away from the definition of the signal.
