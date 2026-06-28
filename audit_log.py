import json
from pathlib import Path
from typing import Any


DEFAULT_LOG_PATH = Path("audit_log.jsonl")


def append_log(entry: dict[str, Any], log_path: Path = DEFAULT_LOG_PATH) -> None:
    """Append one structured audit event as JSON Lines."""
    log_path.parent.mkdir(parents=True, exist_ok=True)
    with log_path.open("a", encoding="utf-8") as log_file:
        json.dump(entry, log_file, ensure_ascii=True)
        log_file.write("\n")


def read_log(log_path: Path = DEFAULT_LOG_PATH, limit: int = 100) -> list[dict[str, Any]]:
    """Return the most recent audit events, newest last."""
    if limit <= 0:
        raise ValueError("limit must be greater than 0")
    if not log_path.exists():
        return []

    entries: list[dict[str, Any]] = []
    with log_path.open("r", encoding="utf-8") as log_file:
        for line in log_file:
            line = line.strip()
            if not line:
                continue
            entries.append(json.loads(line))

    return entries[-limit:]
