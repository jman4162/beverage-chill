"""Print the model-versus-measurement table and write docs/validation.md.

Usage: PYTHONPATH=src uv run python scripts/validate.py [--write-golden]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from beverage_chill.validation import render_markdown, validation_rows

ROOT = Path(__file__).resolve().parent.parent


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write-golden", action="store_true", help="lock the current errors")
    parser.add_argument("--no-towel", action="store_true", help="leave out the wet-towel cases")
    args = parser.parse_args()
    rows = validation_rows(include_towel=not args.no_towel)
    text = render_markdown(rows)
    discussion = Path(__file__).with_name("validation_discussion.md")
    if discussion.exists():
        text += discussion.read_text(encoding="utf-8")
    print(text)
    (ROOT / "docs").mkdir(exist_ok=True)
    (ROOT / "docs" / "validation.md").write_text(text, encoding="utf-8")
    if args.write_golden:
        locked = {r.case_id: None if r.rel_error is None else round(r.rel_error, 4) for r in rows}
        path = ROOT / "tests" / "golden" / "validation_errors.json"
        path.write_text(json.dumps(locked, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
