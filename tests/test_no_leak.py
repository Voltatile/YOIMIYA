"""Licensed match data must never sit among the files we publish."""
import json
import subprocess
from pathlib import Path

import pytest

from etl import demo

ROOT = Path(__file__).resolve().parent.parent
BUNDLE = ROOT / "web/public/data"
BANNED = {".zst", ".jsonl", ".pkl", ".parquet", ".sqlite", ".duckdb"}


def unique_pairs(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key")
    return result


def test_json_rejects_duplicate_keys():
    with pytest.raises(ValueError):
        json.loads('{"team":"hidden","team":"demo"}', object_pairs_hook=unique_pairs)


def published():
    names = subprocess.run(["git", "ls-files", "-co", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True, check=True)
    return [ROOT / n for n in names.stdout.splitlines()]


def test_no_data_files():
    files = published()
    assert files
    assert {p.name for p in (ROOT / "web/public").iterdir()} == {"data"}
    assert [p for p in files if p.suffix in BANNED] == []
    assert [p.name for p in files if p.suffix == ".csv"] == ["callouts.csv"]
    assert not [p for p in files if "public-grid" in p.parts or "dist-grid" in p.parts]


def test_published_bundle_is_the_invented_one(tmp_path):
    """The committed bundle must be what etl.demo makes, so it cannot hold real matches."""
    demo.main(tmp_path / "data")
    made = sorted(p.relative_to(tmp_path / "data") for p in (tmp_path / "data").rglob("*.json"))
    assert made == sorted(p.relative_to(BUNDLE) for p in BUNDLE.rglob("*") if p.is_file())
    index = json.loads((BUNDLE / "index.json").read_text())
    assert index["synthetic"] is True
    assert index["teams"] == json.loads((tmp_path / "data/index.json").read_text())["teams"]
    assert {t["id"]: t["name"] for t in index["teams"]} == {k: v[0] for k, v in demo.TEAMS.items()}
    assert set(json.loads((BUNDLE / "maps.json").read_text())) == set(demo.MAPS)
    for name in made:  # every file, so a real plan or map cannot hide beside the invented index
        assert json.loads((BUNDLE / name).read_text(), object_pairs_hook=unique_pairs) == json.loads((tmp_path / "data" / name).read_text()), name


def test_findings_are_totals_only():
    text = (ROOT / "etl/findings.json").read_text()
    for key in ("grid_event_id", "game_id", "series_id", "player_id", "occurred", "receipts", "roster"):
        assert key not in text
