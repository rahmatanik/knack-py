"""Builder for Knack record filters (the JSON passed as the `filters` query parameter)."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

OPERATORS = {
    "is", "is not", "contains", "does not contain", "starts with", "ends with",
    "is blank", "is not blank", "is higher than", "is lower than",
    "is before", "is after", "is today", "is during the current", "is during the previous",
}


@dataclass(frozen=True)
class Rule:
    field: str
    operator: str
    value: Any = None

    def __post_init__(self) -> None:
        if self.operator not in OPERATORS:
            raise ValueError(f"Unsupported Knack operator: {self.operator!r}")

    def to_dict(self) -> dict:
        d = {"field": self.field, "operator": self.operator}
        if self.value is not None:
            d["value"] = self.value
        return d


@dataclass
class Filter:
    match: str = "and"
    rules: list[Rule] = field(default_factory=list)

    @classmethod
    def all(cls, *rules: Rule) -> "Filter":
        return cls("and", list(rules))

    @classmethod
    def any(cls, *rules: Rule) -> "Filter":
        return cls("or", list(rules))

    def where(self, field_key: str, operator: str, value: Any = None) -> "Filter":
        self.rules.append(Rule(field_key, operator, value))
        return self

    def to_dict(self) -> dict:
        return {"match": self.match, "rules": [r.to_dict() for r in self.rules]}

    def to_param(self) -> str:
        return json.dumps(self.to_dict(), separators=(",", ":"))
