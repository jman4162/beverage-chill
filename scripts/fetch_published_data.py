"""Download SINTEF's published cooling curves and print the crossing times we use.

The CSVs (Thinn, SINTEF blog, Dec 2025) are cached in data_cache/ and not redistributed. Only the
derived crossing times go into src/beverage_chill/data/published_results.json.

Usage: PYTHONPATH=src uv run python scripts/fetch_published_data.py
"""

from __future__ import annotations

import csv
import io
import urllib.request
from pathlib import Path

SOURCES = {
    "sintef-can": "https://datawrapper.dwcdn.net/MDjWk/1/dataset.csv",
    "sintef-bottle": "https://datawrapper.dwcdn.net/2LPQr/1/dataset.csv",
}
CACHE = Path(__file__).resolve().parent.parent / "data_cache"
STEP_S = 30.0  # the series are logged every 30 s


def fetch(name: str, url: str) -> str:
    CACHE.mkdir(exist_ok=True)
    path = CACHE / f"{name}.csv"
    if not path.exists():
        request = urllib.request.Request(url, headers={"User-Agent": "beverage-chill-validation"})
        with urllib.request.urlopen(request, timeout=30) as response:
            path.write_bytes(response.read())
    return path.read_text(encoding="utf-8-sig")


def parse(text: str) -> dict[str, list[float | None]]:
    """Columns after the first (time), as floats; the time column is rebuilt from 30 s steps."""
    sample = text[:2048]
    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t")
    rows = list(csv.reader(io.StringIO(text), dialect))
    header, body = rows[0], rows[1:]
    columns: dict[str, list[float | None]] = {h: [] for h in header[1:]}
    for row in body:
        for name, cell in zip(header[1:], row[1:], strict=False):
            cell = cell.strip().replace(",", ".")
            columns[name].append(float(cell) if cell not in ("", "-", "null") else None)
    return columns


def first_crossing_s(values: list[float | None], threshold: float) -> float | None:
    """Linear interpolation of the first downward crossing of ``threshold``."""
    previous: tuple[float, float] | None = None
    for i, v in enumerate(values):
        if v is None:
            continue
        t = i * STEP_S
        if previous is not None and previous[1] > threshold >= v:
            t0, v0 = previous
            return t0 + (v0 - threshold) * (t - t0) / (v0 - v)
        previous = (t, v)
    return None


def main() -> None:
    for name, url in SOURCES.items():
        columns = parse(fetch(name, url))
        print(f"\n{name}: {len(next(iter(columns.values())))} rows, columns {list(columns)}")
        for column, values in columns.items():
            start = next((v for v in values if v is not None), None)
            crossings = {th: first_crossing_s(values, th) for th in (9.0, 5.0)}
            text = ", ".join(
                f"{th:g} °C at {s / 60:.1f} min" if s is not None else f"{th:g} °C not reached"
                for th, s in crossings.items()
            )
            print(f"  {column:30s} start {start} °C; {text}")


if __name__ == "__main__":
    main()
