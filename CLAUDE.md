# CLAUDE.md

Guidance for Claude Code in this repository.

## What this is

`beverage-chill` (import `beverage_chill`) predicts how long a drink takes to chill and when it
could freeze. Design: `docs/superpowers/specs/2026-12-17-beverage-chill-design.md`. Build plan:
`docs/superpowers/plans/2026-12-17-beverage-chill-v0.1.md`. The model is specified in `MODEL.md`.

## Commands

```bash
uv sync                      # install dev tools
uv run pytest                # tests
uv run ruff check . && uv run ruff format --check .
uv run mypy                  # strict, src only
uv run python scripts/validate.py   # predicted vs measured table
```

## Rules

- Runtime code uses the standard library only. matplotlib lives behind the `viz` extra.
- SI units inside the model (°C, s, kg, m, W). °F, fl oz and minutes only in `units.py`, the CLI
  and display strings.
- Every number in `src/beverage_chill/data/*.json` carries a `source` or an `assumption`.
- Freezer placement factors are fitted only to the Butts & Murillo unwrapped runs. Everything else
  in `published_results.json` is out of sample. Do not change model constants to improve a
  validation number; report the miss instead.
- Towel inputs were fixed before comparing with the wrapped runs. Do not tune them.
- `background-information.local.md` is private and git-ignored. Keep it out of commits.
- Do not push, enable GitHub Pages, or publish to PyPI unless John asks.
