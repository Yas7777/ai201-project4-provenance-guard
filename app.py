from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, request

from audit_log import append_log
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from flask import Flask, jsonify, request

from audit_log import append_log, read_log
from signals import analyze_writing_rhythm


app = Flask(__name__, static_folder="static", template_folder="templates")


def attribution_for(score: float) -> str:
    # todo - how do we figure out how the scores work?
    if score >= 0.75:
        return "likely_ai"
    if score <= 0.44:
        return "likely_human"
    return "uncertain"


def label_for(attribution: str) -> str:
    return {
        "likely_ai": "Likely AI-generated (first signal only)",
        "likely_human": "Likely human-written (first signal only)",
        "uncertain": "Uncertain / mixed signals (first signal only)",
    }[attribution]


@app.post("/submit")
def submit():
    payload = request.get_json()
    text = payload.get("text")
    creator_id = payload.get("creator_id")
    rhythm = analyze_writing_rhythm(text)
    content_id = str(uuid4())
    llm_score = rhythm["score"]
    attribution = attribution_for(llm_score)
    confidence = llm_score
    label = label_for(attribution)

    entry = {
        "content_id": content_id,
        "submission_id": content_id,
        "creator_id": creator_id.strip() if creator_id else None,
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace(
            "+00:00", "Z"
        ),
        "attribution": attribution,
        "confidence": confidence,
        "llm_score": llm_score,
        "signal_1_score": llm_score,
        "status": "classified",
    }
    append_log(entry, Path(app.config["AUDIT_LOG_PATH"]))

    return (
        jsonify(
            {
                "content_id": content_id,
                "submission_id": content_id,
                "attribution": attribution,
                "confidence": confidence,
                "label": label,
                "signal_1": rhythm,
            }
        ),
        201,
    )


@app.get("/log")
def get_log():
    limit = int(request.args.get("limit", default=100, type=int))
    if limit is None or limit <= 0:
        return jsonify({"error": "Invalid limit parameter"}), 400
    log_entries = read_log(Path(app.config["AUDIT_LOG_PATH"]), limit)
    return jsonify(log_entries), 200


if __name__ == "__main__":
    app.run(debug=True, host="<IP_ADDRESS>", port=5000)
