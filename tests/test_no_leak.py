"""Licensed match data must never sit among the files we publish."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {".cache", "node_modules", "dist", ".git", "__pycache__", ".pytest_cache"}
BANNED = {".zst", ".jsonl", ".pkl", ".parquet", ".sqlite", ".duckdb"}


def published():
    for folder, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in SKIP]
        yield from (Path(folder) / f for f in files)


def test_no_data_files():
    assert [p for p in published() if p.suffix in BANNED] == []
    assert [p.name for p in published() if p.suffix == ".csv"] == ["callouts.csv"]


def test_bundle_holds_aggregates_only():
    for p in (ROOT / "web/public/data").rglob("*.json"):
        text = p.read_text()
        for key in ("grid_event_id", "game_id", "series_id", "player_id", "occurred"):
            assert key not in text, (p.name, key)
        for sides in json.loads(text).get("maps", {}).values() if p.parent.name == "teams" else ():
            for s in sides.values():
                assert all(len(q["receipts"]) <= 6 for q in s["patterns"])
