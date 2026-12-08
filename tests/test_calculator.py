from __future__ import annotations

import math

import pytest

from k_const_qty.calculator import (
    DEFAULT_WASTAGE,
    LineItem,
    QuantityBook,
    block_quantity,
    concrete_beam,
    concrete_column,
    concrete_footing,
    concrete_slab,
    concrete_wall,
    formwork_beam,
    formwork_column,
    formwork_slab,
    formwork_wall,
    mortar_volume,
    rebar_by_spacing,
    rebar_unit_weight,
    rebar_weight,
    tile_quantity,
)


# -- concrete ---------------------------------------------------------------
def test_slab_volume_with_openings_and_wastage():
    item = concrete_slab(12.0, 8.4, 150, openings_m2=3.6)
    assert item.net_quantity == pytest.approx(14.58)          # (100.8 - 3.6) * 0.15
    assert item.wastage_rate == pytest.approx(DEFAULT_WASTAGE["concrete"])
    assert item.total_quantity == pytest.approx(14.58 * 1.03)
    assert item.unit == "m3"


def test_slab_requires_area_after_openings():
    with pytest.raises(ValueError):
        concrete_slab(2.0, 2.0, 150, openings_m2=4.0)


def test_wall_volume_deducts_openings():
    item = concrete_wall(24.0, 3.2, 200, openings_m2=5.4)
    assert item.net_quantity == pytest.approx((24 * 3.2 - 5.4) * 0.2)


def test_column_volume_with_count():
    item = concrete_column(400, 400, 3.2, count=8)
    assert item.net_quantity == pytest.approx(0.4 * 0.4 * 3.2 * 8)


def test_beam_deducts_slab_thickness():
    item = concrete_beam(300, 650, 12.0, count=6, slab_thickness_mm=150)
    assert item.net_quantity == pytest.approx(0.3 * 0.5 * 12.0 * 6)


def test_beam_depth_must_exceed_slab():
    with pytest.raises(ValueError):
        concrete_beam(300, 150, 6.0, slab_thickness_mm=150)


def test_footing_volume():
    item = concrete_footing(2.0, 2.0, 500, count=8)
    assert item.net_quantity == pytest.approx(2.0 * 2.0 * 0.5 * 8)


def test_zero_wastage_override():
    item = concrete_slab(10.0, 10.0, 100, wastage=0.0)
    assert item.total_quantity == pytest.approx(10.0)


# -- formwork ---------------------------------------------------------------
def test_slab_formwork_area():
    item = formwork_slab(12.0, 8.4, openings_m2=3.6)
    assert item.net_quantity == pytest.approx(97.2)
    assert item.unit == "m2"


def test_wall_formwork_both_faces():
    item = formwork_wall(24.0, 3.2, openings_m2=5.4)
    assert item.net_quantity == pytest.approx(142.8)


def test_wall_formwork_single_face():
    item = formwork_wall(10.0, 3.0, faces=1, wastage=0.0)
    assert item.net_quantity == pytest.approx(30.0)


def test_column_formwork_perimeter():
    item = formwork_column(400, 400, 3.2, count=8, wastage=0.0)
    assert item.net_quantity == pytest.approx(1.6 * 3.2 * 8)


def test_beam_formwork_sides_and_soffit():
    item = formwork_beam(300, 650, 12.0, count=6, slab_thickness_mm=150, wastage=0.0)
    assert item.net_quantity == pytest.approx((2 * 0.5 * 12.0 + 0.3 * 12.0) * 6)


# -- rebar ------------------------------------------------------------------
def test_rebar_unit_weight_d13():
    assert rebar_unit_weight(13) == pytest.approx(169 / 162.2)
    assert rebar_unit_weight(10) == pytest.approx(100 / 162.2)


def test_rebar_weight_with_lap_and_wastage():
    item = rebar_weight(13, 8.0, count=40, lap_ratio=0.05)
    expected_net = (169 / 162.2) * 8.0 * 1.05 * 40
    assert item.net_quantity == pytest.approx(expected_net)
    assert item.total_quantity == pytest.approx(expected_net * 1.03)


def test_rebar_by_spacing_counts_bars_in_both_directions():
    item = rebar_by_spacing(12.0, 8.4, spacing_mm=200, diameter_mm=13, cover_m=0.04, wastage=0.0)
    # 8.32 / 0.2 -> 41 + 1 = 42 bars of 12 m, 11.92 / 0.2 -> 59 + 1 = 60 bars of 8.4 m
    expected_length = 42 * 12.0 + 60 * 8.4
    assert item.net_quantity == pytest.approx((169 / 162.2) * expected_length)
    assert item.spec == "D13@200 both ways"


def test_rebar_by_spacing_one_way():
    item = rebar_by_spacing(12.0, 8.4, spacing_mm=200, diameter_mm=13, cover_m=0.04, both_directions=False, wastage=0.0)
    assert item.net_quantity == pytest.approx((169 / 162.2) * 42 * 12.0)


def test_rebar_by_spacing_rejects_bad_cover():
    with pytest.raises(ValueError):
        rebar_by_spacing(1.0, 1.0, spacing_mm=200, diameter_mm=13, cover_m=0.6)


# -- finishes ---------------------------------------------------------------
def test_tile_count_rounds_up_and_reports_boxes():
    item = tile_quantity(96.0, 600, 600, per_box=4)
    assert item.net_quantity == pytest.approx(96 / 0.36)
    assert item.total_quantity == 280
    assert "70 boxes" in item.note


def test_tile_wastage_override():
    item = tile_quantity(36.0, 600, 600, wastage=0.0)
    assert item.total_quantity == 100


def test_block_count():
    item = block_quantity(63.4)
    expected = math.ceil(63.4 / (0.39 * 0.19) * 1.03)
    assert item.total_quantity == expected


def test_mortar_volume():
    item = mortar_volume(96.0, 30)
    assert item.net_quantity == pytest.approx(2.88)
    assert item.total_quantity == pytest.approx(2.88 * 1.10)


# -- line items and book ----------------------------------------------------
def test_line_item_rejects_negative_quantity():
    with pytest.raises(ValueError):
        LineItem(part="X", item="Y", spec="", net_quantity=-1, unit="m3")


def test_quantity_book_totals_by_unit():
    book = QuantityBook()
    book.add(concrete_slab(10.0, 10.0, 100, wastage=0.0))
    book.add(concrete_slab(5.0, 5.0, 100, wastage=0.0))
    book.add(formwork_slab(10.0, 10.0, wastage=0.0))
    totals = book.totals()
    assert totals["m3"] == pytest.approx(12.5)
    assert totals["m2"] == pytest.approx(100.0)


def test_quantity_book_markdown_contains_rows_and_totals():
    book = QuantityBook(title="Test sheet")
    book.add(concrete_column(400, 400, 3.0, count=2))
    text = book.to_markdown()
    assert "Test sheet" in text
    assert "| 1 |" in text
    assert "Concrete" in text
    assert "**Totals**" in text
    assert "m3" in text


def test_quantity_book_csv_header_and_writing(tmp_path):
    book = QuantityBook()
    book.add(rebar_weight(13, 8.0, count=2))
    text = book.to_csv()
    header = text.splitlines()[0]
    assert header.startswith("no,part,item,spec,net_quantity")
    path = tmp_path / "q.csv"
    book.write_csv(str(path))
    assert path.read_text(encoding="utf-8-sig").count("\n") == 2


def test_formatting_uses_unit_specific_digits():
    item = concrete_slab(1.0, 1.0, 125, wastage=0.0)
    assert item.format_net() == "0.125"
    count_item = tile_quantity(10.0, 300, 300, wastage=0.0)
    assert count_item.format_total() == "112"
