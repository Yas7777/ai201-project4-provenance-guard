from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

from audit_log import append_log, read_log
from labels import generate_transparency_label
from signals import (
    analyze_writing_rhythm,
    analyze_vocabulary_variety,
    calculate_confidence_score,
)

submissions = {}
appeals = {}


app = Flask(__name__, static_folder="static", template_folder="templates")
app.config["AUDIT_LOG_PATH"] = "audit_log.jsonl"

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://",
)


def utc_timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
        "+00:00", "Z"
    )


def attribution_from_confidence(confidence):
    if confidence >= 0.75:
        return "likely_ai"
    if confidence <= 0.44:
        return "likely_human"
    return "uncertain"


@app.get("/")
def index():
    return jsonify(
        {
            "name": "Provenance Guard API",
            "endpoints": {
                "submit": "POST /submit",
                "appeal": "POST /appeal",
                "log": "GET /log",
            },
        }
    ), 200



@app.post("/submit")
@limiter.limit("10 per minute;100 per day")
def submit():
    payload = request.get_json() or {}
    text = payload.get("text")
    creator_id = payload.get("creator_id")

    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "text must be a non-empty string"}), 400
    if not isinstance(creator_id, str) or not creator_id.strip():
        return jsonify({"error": "creator_id must be a non-empty string"}), 400

    rhythm = analyze_writing_rhythm(text)
    vocabulary = analyze_vocabulary_variety(text)

    word_count = rhythm["raw_features"]["word_count"]
    sentence_count = rhythm["raw_features"]["sentence_count"]

    confidence = calculate_confidence_score(
        writing_rhythm_score=rhythm["score"],
        vocabulary_variety_score=vocabulary["score"],
        word_count=word_count,
        sentence_count=sentence_count,
    )

    label_result = generate_transparency_label(confidence)

    content_id = str(uuid4())
    attribution = attribution_from_confidence(confidence)

    entry = {
        "event_type": "classification",
        "content_id": content_id,
        "submission_id": content_id,
        "creator_id": creator_id.strip(),
        "timestamp": utc_timestamp(),
        "attribution": attribution,
        "confidence": confidence,
        "signal_1_score": rhythm["score"],
        "signal_2_score": vocabulary["score"],
        "writing_rhythm_score": rhythm["score"],
        "vocabulary_variety_score": vocabulary["score"],
        "label": label_result["label"],
        "status": "classified",
        "appeal_filed": False,
    }
    submissions[content_id] = {
        "content_id": content_id,
        "creator_id": creator_id.strip(),
        "text": text,
        "status": "classified",
        "appeal_filed": False,
        "classification": entry,
    }
    append_log(entry, Path(app.config["AUDIT_LOG_PATH"]))

    return jsonify(
        {
            "content_id": content_id,
            "submission_id": content_id,
            "attribution": attribution,
            "confidence": confidence,
            "label": label_result["label"],
            "label_text": label_result["label_text"],
            "confidence_level": label_result["confidence_level"],
            "explanation": label_result["explanation"],
            "appeal_available": label_result["appeal_available"],
            "signals": {
                "writing_rhythm": rhythm,
                "vocabulary_variety": vocabulary,
            },
        }
    ), 201


@app.post("/appeal")
def submit_appeal():
    payload = request.get_json() or {}
    content_id = payload.get("content_id") or payload.get("submission_id")
    creator_reasoning = payload.get("creator_reasoning") or payload.get("appeal_reason")

    if not isinstance(content_id, str) or not content_id.strip():
        return jsonify({"error": "content_id must be a non-empty string"}), 400
    if not isinstance(creator_reasoning, str) or not creator_reasoning.strip():
        return jsonify({"error": "creator_reasoning must be a non-empty string"}), 400

    content_id = content_id.strip()
    submission = submissions.get(content_id)
    if submission is None:
        matching_entries = [
            entry
            for entry in read_log(Path(app.config["AUDIT_LOG_PATH"]))
            if entry.get("content_id") == content_id
            and entry.get("event_type", "classification") == "classification"
        ]
        if not matching_entries:
            return jsonify({"error": "content_id was not found"}), 404
        submission = {
            "content_id": content_id,
            "creator_id": matching_entries[-1].get("creator_id"),
            "status": "classified",
            "appeal_filed": False,
            "classification": matching_entries[-1],
        }
        submissions[content_id] = submission

    appeal_id = str(uuid4())
    submission["status"] = "under_review"
    submission["appeal_filed"] = True
    submission["appeal_id"] = appeal_id
    submission["appeal_reasoning"] = creator_reasoning.strip()

    original = submission["classification"]
    appeal_entry = {
        "event_type": "appeal_submitted",
        "appeal_id": appeal_id,
        "content_id": content_id,
        "submission_id": content_id,
        "creator_id": submission["creator_id"],
        "timestamp": utc_timestamp(),
        "attribution": original["attribution"],
        "confidence": original["confidence"],
        "signal_1_score": original["signal_1_score"],
        "signal_2_score": original["signal_2_score"],
        "writing_rhythm_score": original["writing_rhythm_score"],
        "vocabulary_variety_score": original["vocabulary_variety_score"],
        "label": original["label"],
        "previous_status": original.get("status", "classified"),
        "status": "under_review",
        "appeal_filed": True,
        "appeal_reasoning": creator_reasoning.strip(),
    }
    appeals[appeal_id] = appeal_entry
    append_log(appeal_entry, Path(app.config["AUDIT_LOG_PATH"]))

    return jsonify(
        {
            "appeal_id": appeal_id,
            "content_id": content_id,
            "submission_id": content_id,
            "status": "under_review",
            "message": "Appeal received and logged.",
        }
    ), 201


@app.get("/log")
def get_log():
    limit = int(request.args.get("limit", default=100, type=int))
    if limit is None or limit <= 0:
        return jsonify({"error": "Invalid limit parameter"}), 400
    log_entries = read_log(Path(app.config["AUDIT_LOG_PATH"]), limit)
    return jsonify({"entries": log_entries}), 200




if __name__ == "__main__":
    app.run(debug=True, host="127.0.0.1", port=5000)
