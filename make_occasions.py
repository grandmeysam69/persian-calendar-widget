"""Builds assets/occasions.json - the offline occasion bundle shipped with the app."""
from __future__ import annotations

import json
from pathlib import Path

import datasource

YEARS = (1404, 1405, 1406)


def main() -> None:
    out: dict[str, dict] = {}
    for year in YEARS:
        out[str(year)] = {}
        for month in range(1, 13):
            try:
                block = datasource.fetch_month_network(year, month)
            except Exception:
                block = {"events": {}, "holidays": []}
            out[str(year)][str(month)] = block
            print(f"{year}/{month:02d}: {len(block.get('events') or {})} days", flush=True)

    path = Path("assets") / "occasions.json"
    path.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    size = path.stat().st_size / 1024
    print(f"written {path} ({size:.0f} KB)")


if __name__ == "__main__":
    main()
