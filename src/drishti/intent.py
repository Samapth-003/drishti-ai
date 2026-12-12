"""Offline multilabel instruction planner, trained on labeled requests."""

from collections import Counter
from functools import lru_cache
from importlib.resources import files
import json
import math
import re

from .html import FIELDS


def features(text):
    words = re.findall(r"[^\W_]+", text.casefold())
    terms = Counter("w:" + word for word in words)
    for word in words:
        padded = "^" + word + "$"
        for i in range(len(padded) - 2):
            terms["c:" + padded[i:i+3]] += 0.28
    length = math.sqrt(sum(x*x for x in terms.values())) or 1.0
    return {key: value / length for key, value in terms.items()}


@lru_cache(maxsize=1)
def model():
    return json.loads(files("drishti").joinpath("models", "intent.json").read_text(encoding="utf-8"))


def scores(parameters, text):
    vector = features(text)
    return {label: row["bias"] + sum(value * row["weights"].get(key, 0.0)
                                      for key, value in vector.items())
            for label, row in parameters["classes"].items()}


def select(parameters, text):
    margins = scores(parameters, text)
    return [label for label in FIELDS if margins[label] >= parameters["threshold"]]


def plan(instruction):
    if not isinstance(instruction, str) or not 0 < len(instruction.strip()) or len(instruction) > 1000:
        raise ValueError("Use an instruction of 1 to 1000 characters.")
    return select(model(), instruction)


_TOPIC = re.compile(
    r"\b(?:passages?|paragraphs?|excerpts?|sentences?|quotes?|tables?|rows?)\s+"
    r"(?:about|on|concerning|mentioning|related to|that mention|which mention)\s+(.+)",
    re.IGNORECASE,
)


def topic(instruction, fields):
    """Extract a simple topic only from a request for text or a table."""
    if not {"passages", "tables"}.intersection(fields):
        return ""
    match = _TOPIC.search(instruction)
    return match[1].strip(" ?.!,") if match else ""
