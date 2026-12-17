"""Loading packaged JSON data and looking up entries by id."""

from __future__ import annotations

import difflib
import json
from collections.abc import Iterable
from functools import cache
from importlib import resources
from typing import Any


class UnknownIdError(KeyError):
    """An id that is not in a catalog. The message names close matches."""

    def __init__(self, kind: str, value: str, known: Iterable[str]) -> None:
        matches = difflib.get_close_matches(value, list(known), n=3, cutoff=0.5)
        message = f"unknown {kind} {value!r}"
        if matches:
            message += f"; did you mean: {', '.join(matches)}?"
        super().__init__(message)
        self.message = message

    def __str__(self) -> str:
        return self.message


@cache
def load_json(name: str) -> Any:
    """Read ``data/<name>`` from the installed package."""
    text = resources.files("beverage_chill").joinpath("data", name).read_text(encoding="utf-8")
    return json.loads(text)
