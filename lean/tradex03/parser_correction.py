"""Narrow lexical repairs proven from discrepant original Telegram text."""

import re
from datetime import datetime

REVISION_UTC = datetime.fromisoformat("2026-11-29T00:09:45.821169+00:00")


def prospective_text(row):
    if datetime.fromisoformat(row["date"]) >= REVISION_UTC:
        return correct(row["text"])
    return row["text"]


# At the start of the second line allow a price only, then end of line.
# Do not join words, bullets, TP/SL labels or ranges without a separator.
SPLIT_RANGE = re.compile(
    r"(?<=\d)([ \t]*[-–][ \t]*)\r?\n[ \t]*(?=\d+(?:[.,]\d+)?[ \t]*(?:\r?\n|$))"
)
ADJACENT_STOP = re.compile(r"\bSL(?=\d)", re.IGNORECASE)
AMBIGUOUS_PUNCTUATION = re.compile(r"(?m)^(\s*\d{4}\.\d+)\.\s+(\d{4}\.\d+\s*)$")
RESULT_FIRST = re.compile(r"^\s*TP\s*\d+\s*[+−-]\s*\d+(?:[.,]\d+)?\s*PIPS?\b", re.I)


def correct(text):
    return ADJACENT_STOP.sub("SL ", SPLIT_RANGE.sub(r"\1", text))


def censor_report(text):
    return "" if RESULT_FIRST.match(text) else correct(text)


def interpret_ambiguous_range(text):
    return AMBIGUOUS_PUNCTUATION.sub(r"\1 - \2", correct(text))
