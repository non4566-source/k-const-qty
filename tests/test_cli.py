from __future__ import annotations

import csv
import json

from k_const_qty.cli import main


def test_demo_prints_takeoff_table(capsys):
    assert main(["demo"]) == 0
    out = capsys.readouterr().out
    assert "Demo take-off" in out
    assert "Concrete" in out
    assert "Formwork" in out
    assert "Rebar" in out
    assert "**Totals**" in out


def test_slab_command_with_formwork_and_json(capsys):
    assert main(["slab", "--length", "12", "--width", "8.4", "--thickness", "150", "--openings", "3.6", "--formwork", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["title"] == "Take-off: slab"
    items = {row["item"]: row for row in payload["items"]}
    assert items["Concrete"]["net_quantity"] == 14.58
    assert items["Formwork"]["net_quantity"] == 97.2
    assert payload["totals"]["m3"] > 14.58


def test_tile_command_parses_size(capsys):
    assert main(["tile", "--area", "96", "--tile", "600x600", "--per-box", "4", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    row = payload["items"][0]
    assert row["total_quantity"] == 280
    assert "70 boxes" in row["note"]


def test_csv_output_to_file(tmp_path, capsys):
    path = tmp_path / "out.csv"
    assert main(["demo", "--format", "csv", "--out", str(path)]) == 0
    assert "written" in capsys.readouterr().out
    with path.open(newline="", encoding="utf-8-sig") as handle:
        rows = list(csv.DictReader(handle))
    assert rows and set(rows[0]) >= {"no", "part", "item", "total_quantity", "unit"}


def test_rebar_command(capsys):
    assert main(["rebar", "--diameter", "13", "--length", "8", "--count", "40", "--lap", "0.05", "--format", "json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["items"][0]["unit"] == "kg"
    assert payload["items"][0]["net_quantity"] > 300
