from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, request

from audit_log import append_log, read_log

from signal import (
    analyze_writing_rhythm,
    analyze_vocabulary_variety,
    calculate_confidence_score,
)
from labels import generate_transparency_label

submissions = {}
appeals = {}


app = Flask(__name__, static_folder="static", template_folder="templates")




@app.post("/submit")
def submit():
    payload = request.get_json() or {}
    text = payload.get("text")
    creator_id = payload.get("creator_id")

    if not isinstance(text, str) or not text.strip():
        return jsonify({"error": "text must be a non-empty string"}), 400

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

    if confidence >= 0.75:
        attribution = "likely_ai"
    elif confidence <= 0.44:
        attribution = "likely_human"
    else:
        attribution = "uncertain"

    entry = {
        "content_id": content_id,
        "submission_id": content_id,
        "creator_id": creator_id.strip() if creator_id else None,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "attribution": attribution,
        "confidence": confidence,
        "signal_1_score": rhythm["score"],
        "signal_2_score": vocabulary["score"],
        "writing_rhythm_score": rhythm["score"],
        "vocabulary_variety_score": vocabulary["score"],
        "label": label_result["label"],
        "status": "classified",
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


@app.get("/log")
def get_log():
    limit = int(request.args.get("limit", default=100, type=int))
    if limit is None or limit <= 0:
        return jsonify({"error": "Invalid limit parameter"}), 400
    log_entries = read_log(Path(app.config["AUDIT_LOG_PATH"]), limit)
    return jsonify(log_entries), 200




if __name__ == "__main__":
    app.run(debug=True, host="<IP_ADDRESS>", port=5000)
