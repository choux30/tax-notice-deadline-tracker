import json
from pathlib import Path

from app.schemas import Problem, Rule


def catalog() -> list[Rule]:
    return [Rule(**row) for row in json.loads(Path(__file__).with_name("rules.json").read_text())]


def lookup(code: str, rules: list[Rule]) -> Rule:
    for r in rules:
        if code.upper().strip() in [r.notice_type, *r.aliases]:
            return r
    raise Problem(
        "unknown_notice",
        "Supported types include "
        + ", ".join(c for r in rules for c in [r.notice_type, *r.aliases])
        + ".",
    )
