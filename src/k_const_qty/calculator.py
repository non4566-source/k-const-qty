"""Quantity take-off helpers for Korean building sites.

Covers the everyday items a site engineer or 공무 담당 recalculates by hand:
concrete volume, formwork area, rebar weight, tiles/blocks and mortar, with an
explicit wastage (할증) rate per material.

The formulas are the standard geometric ones used in Korean quantity take-off
(물량산출) practice. Wastage defaults are **field-typical values**, not a legal
standard: always confirm them against the project specification before using
the output for ordering.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field
from typing import Iterable

# Field-typical wastage (할증) rates. Override per project.
DEFAULT_WASTAGE: dict[str, float] = {
    "concrete": 0.03,
    "formwork": 0.05,
    "rebar": 0.03,
    "tile": 0.05,
    "block": 0.03,
    "mortar": 0.10,
}

# Korean rebar unit weight: W(kg/m) = d^2 / 162.2  (d in mm, nominal)
REBAR_DIVISOR = 162.2


def _positive(name: str, value: float) -> float:
    if value <= 0:
        raise ValueError(f"{name} must be positive (got {value})")
    return float(value)


def _non_negative(name: str, value: float) -> float:
    if value < 0:
        raise ValueError(f"{name} must be non-negative (got {value})")
    return float(value)


def _wastage(kind: str, wastage: float | None) -> float:
    rate = DEFAULT_WASTAGE[kind] if wastage is None else float(wastage)
    if rate < 0:
        raise ValueError("wastage must be non-negative")
    return rate


def _ceil_with_wastage(net: float, rate: float) -> int:
    """Apply wastage then round up, after stripping float noise."""

    return math.ceil(round(net * (1 + rate), 6))


@dataclass(frozen=True, slots=True)
class LineItem:
    """One row of a quantity take-off sheet."""

    part: str
    item: str
    spec: str
    net_quantity: float
    unit: str
    wastage_rate: float = 0.0
    note: str = ""
    round_up: bool = False

    def __post_init__(self) -> None:
        if self.net_quantity < 0:
            raise ValueError("net_quantity must be non-negative")
        if self.wastage_rate < 0:
            raise ValueError("wastage_rate must be non-negative")

    @property
    def wastage_quantity(self) -> float:
        return self.net_quantity * self.wastage_rate

    @property
    def total_quantity(self) -> float:
        """Net quantity including wastage (rounded up when the unit is counted)."""

        # Round away float noise first: 266.666...*1.05 must not become 281.
        value = round(self.net_quantity * (1 + self.wastage_rate), 6)
        return float(math.ceil(value)) if self.round_up else value

    def format_total(self) -> str:
        if self.round_up or self.unit in {"EA", "장", "본", "개"}:
            return f"{self.total_quantity:,.0f}"
        digits = 3 if self.unit in {"m3", "m³"} else 2 if self.unit in {"m2", "m²"} else 1
        return f"{self.total_quantity:,.{digits}f}"

    def format_net(self) -> str:
        digits = 3 if self.unit in {"m3", "m³"} else 2 if self.unit in {"m2", "m²"} else 1
        return f"{self.net_quantity:,.{digits}f}"


@dataclass
class QuantityBook:
    """A collection of line items with Markdown/CSV output."""

    title: str = "물량산출서 (Quantity take-off)"
    items: list[LineItem] = field(default_factory=list)

    def add(self, item: LineItem) -> LineItem:
        self.items.append(item)
        return item

    def extend(self, items: Iterable[LineItem]) -> None:
        for item in items:
            self.add(item)

    def totals(self) -> dict[str, float]:
        totals: dict[str, float] = {}
        for item in self.items:
            totals[item.unit] = totals.get(item.unit, 0.0) + item.total_quantity
        return totals

    def to_markdown(self) -> str:
        lines = [f"### {self.title}", ""]
        lines.append("| No | Part | Item | Spec | Net | Wastage | Total | Unit | Note |")
        lines.append("|---:|---|---|---|---:|---:|---:|---:|---|")
        for i, item in enumerate(self.items, start=1):
            lines.append(
                f"| {i} | {item.part} | {item.item} | {item.spec} | {item.format_net()} | "
                f"{item.wastage_rate * 100:.0f}% | {item.format_total()} | {item.unit} | {item.note} |"
            )
        lines.append("")
        lines.append("**Totals**")
        for unit, total in self.totals().items():
            digits = 3 if unit in {"m3", "m³"} else 2 if unit in {"m2", "m²"} else 1
            value = f"{total:,.0f}" if unit in {"EA", "장", "본", "개"} else f"{total:,.{digits}f}"
            lines.append(f"- {value} {unit}")
        return "\n".join(lines)

    def to_csv(self) -> str:
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(["no", "part", "item", "spec", "net_quantity", "wastage_rate", "total_quantity", "unit", "note"])
        for i, item in enumerate(self.items, start=1):
            writer.writerow(
                [
                    i,
                    item.part,
                    item.item,
                    item.spec,
                    f"{item.net_quantity:.4f}",
                    f"{item.wastage_rate:.3f}",
                    f"{item.total_quantity:.4f}",
                    item.unit,
                    item.note,
                ]
            )
        return buffer.getvalue()

    def write_csv(self, path: str) -> str:
        with open(path, "w", newline="", encoding="utf-8-sig") as handle:
            handle.write(self.to_csv())
        return path


# --------------------------------------------------------------------------
# Concrete
# --------------------------------------------------------------------------
def concrete_slab(
    length_m: float,
    width_m: float,
    thickness_mm: float,
    openings_m2: float = 0.0,
    count: int = 1,
    wastage: float | None = None,
    part: str = "SLAB",
) -> LineItem:
    """Slab concrete volume.

    ``openings_m2`` is deducted from the plan area before multiplying by the
    thickness (typical for stair/elevator openings).
    """

    _positive("length_m", length_m)
    _positive("width_m", width_m)
    _positive("thickness_mm", thickness_mm)
    _non_negative("openings_m2", openings_m2)
    if count < 1:
        raise ValueError("count must be >= 1")
    area = length_m * width_m * count - openings_m2
    if area <= 0:
        raise ValueError("openings leave no slab area")
    volume = area * thickness_mm / 1000.0
    return LineItem(
        part=part,
        item="Concrete",
        spec=f"SLAB t={thickness_mm:g}mm",
        net_quantity=volume,
        unit="m3",
        wastage_rate=_wastage("concrete", wastage),
        note=f"{length_m:g}x{width_m:g}m" + (f", openings {openings_m2:g}m2" if openings_m2 else ""),
    )


def concrete_wall(
    length_m: float,
    height_m: float,
    thickness_mm: float,
    openings_m2: float = 0.0,
    count: int = 1,
    wastage: float | None = None,
    part: str = "WALL",
) -> LineItem:
    _positive("length_m", length_m)
    _positive("height_m", height_m)
    _positive("thickness_mm", thickness_mm)
    _non_negative("openings_m2", openings_m2)
    if count < 1:
        raise ValueError("count must be >= 1")
    area = length_m * height_m * count - openings_m2
    if area <= 0:
        raise ValueError("openings leave no wall area")
    return LineItem(
        part=part,
        item="Concrete",
        spec=f"WALL t={thickness_mm:g}mm",
        net_quantity=area * thickness_mm / 1000.0,
        unit="m3",
        wastage_rate=_wastage("concrete", wastage),
        note=f"L={length_m:g}m H={height_m:g}m" + (f", openings {openings_m2:g}m2" if openings_m2 else ""),
    )


def concrete_column(
    width_mm: float,
    depth_mm: float,
    height_m: float,
    count: int = 1,
    wastage: float | None = None,
    part: str = "COLUMN",
) -> LineItem:
    _positive("width_mm", width_mm)
    _positive("depth_mm", depth_mm)
    _positive("height_m", height_m)
    if count < 1:
        raise ValueError("count must be >= 1")
    section = width_mm / 1000.0 * depth_mm / 1000.0
    return LineItem(
        part=part,
        item="Concrete",
        spec=f"COLUMN {width_mm:g}x{depth_mm:g}",
        net_quantity=section * height_m * count,
        unit="m3",
        wastage_rate=_wastage("concrete", wastage),
        note=f"H={height_m:g}m x {count}ea",
    )


def concrete_beam(
    width_mm: float,
    depth_mm: float,
    length_m: float,
    count: int = 1,
    slab_thickness_mm: float = 0.0,
    wastage: float | None = None,
    part: str = "BEAM",
) -> LineItem:
    """Beam concrete volume.

    ``slab_thickness_mm`` is subtracted from the beam depth so the slab volume
    is not counted twice (beam depth measured from slab top).
    """

    _positive("width_mm", width_mm)
    _positive("depth_mm", depth_mm)
    _positive("length_m", length_m)
    _non_negative("slab_thickness_mm", slab_thickness_mm)
    if count < 1:
        raise ValueError("count must be >= 1")
    effective_depth = depth_mm - slab_thickness_mm
    if effective_depth <= 0:
        raise ValueError("beam depth must exceed slab thickness")
    volume = width_mm / 1000.0 * effective_depth / 1000.0 * length_m * count
    return LineItem(
        part=part,
        item="Concrete",
        spec=f"BEAM {width_mm:g}x{depth_mm:g}",
        net_quantity=volume,
        unit="m3",
        wastage_rate=_wastage("concrete", wastage),
        note=f"L={length_m:g}m x {count}ea" + (f", slab {slab_thickness_mm:g}mm deducted" if slab_thickness_mm else ""),
    )


def concrete_footing(
    length_m: float,
    width_m: float,
    depth_mm: float,
    count: int = 1,
    wastage: float | None = None,
    part: str = "FOOTING",
) -> LineItem:
    _positive("length_m", length_m)
    _positive("width_m", width_m)
    _positive("depth_mm", depth_mm)
    if count < 1:
        raise ValueError("count must be >= 1")
    return LineItem(
        part=part,
        item="Concrete",
        spec=f"FOOTING {length_m:g}x{width_m:g}",
        net_quantity=length_m * width_m * depth_mm / 1000.0 * count,
        unit="m3",
        wastage_rate=_wastage("concrete", wastage),
        note=f"D={depth_mm:g}mm x {count}ea",
    )


# --------------------------------------------------------------------------
# Formwork
# --------------------------------------------------------------------------
def formwork_slab(
    length_m: float,
    width_m: float,
    openings_m2: float = 0.0,
    count: int = 1,
    wastage: float | None = None,
    part: str = "SLAB",
) -> LineItem:
    _positive("length_m", length_m)
    _positive("width_m", width_m)
    _non_negative("openings_m2", openings_m2)
    if count < 1:
        raise ValueError("count must be >= 1")
    area = length_m * width_m * count - openings_m2
    if area <= 0:
        raise ValueError("openings leave no slab area")
    return LineItem(
        part=part,
        item="Formwork",
        spec="SLAB soffit",
        net_quantity=area,
        unit="m2",
        wastage_rate=_wastage("formwork", wastage),
        note=f"{length_m:g}x{width_m:g}m" + (f", openings {openings_m2:g}m2" if openings_m2 else ""),
    )


def formwork_wall(
    length_m: float,
    height_m: float,
    openings_m2: float = 0.0,
    faces: int = 2,
    count: int = 1,
    wastage: float | None = None,
    part: str = "WALL",
) -> LineItem:
    _positive("length_m", length_m)
    _positive("height_m", height_m)
    _non_negative("openings_m2", openings_m2)
    if faces not in (1, 2):
        raise ValueError("faces must be 1 or 2")
    if count < 1:
        raise ValueError("count must be >= 1")
    area = (length_m * height_m * count - openings_m2) * faces
    if area <= 0:
        raise ValueError("openings leave no wall area")
    return LineItem(
        part=part,
        item="Formwork",
        spec=f"WALL {faces} faces",
        net_quantity=area,
        unit="m2",
        wastage_rate=_wastage("formwork", wastage),
        note=f"L={length_m:g}m H={height_m:g}m",
    )


def formwork_column(
    width_mm: float,
    depth_mm: float,
    height_m: float,
    count: int = 1,
    wastage: float | None = None,
    part: str = "COLUMN",
) -> LineItem:
    _positive("width_mm", width_mm)
    _positive("depth_mm", depth_mm)
    _positive("height_m", height_m)
    if count < 1:
        raise ValueError("count must be >= 1")
    perimeter = 2 * (width_mm + depth_mm) / 1000.0
    return LineItem(
        part=part,
        item="Formwork",
        spec=f"COLUMN {width_mm:g}x{depth_mm:g}",
        net_quantity=perimeter * height_m * count,
        unit="m2",
        wastage_rate=_wastage("formwork", wastage),
        note=f"H={height_m:g}m x {count}ea",
    )


def formwork_beam(
    width_mm: float,
    depth_mm: float,
    length_m: float,
    count: int = 1,
    slab_thickness_mm: float = 0.0,
    wastage: float | None = None,
    part: str = "BEAM",
) -> LineItem:
    """Beam formwork: two sides plus soffit, below the slab."""

    _positive("width_mm", width_mm)
    _positive("depth_mm", depth_mm)
    _positive("length_m", length_m)
    _non_negative("slab_thickness_mm", slab_thickness_mm)
    if count < 1:
        raise ValueError("count must be >= 1")
    effective_depth = depth_mm - slab_thickness_mm
    if effective_depth <= 0:
        raise ValueError("beam depth must exceed slab thickness")
    side_area = 2 * effective_depth / 1000.0 * length_m
    soffit_area = width_mm / 1000.0 * length_m
    return LineItem(
        part=part,
        item="Formwork",
        spec=f"BEAM {width_mm:g}x{depth_mm:g}",
        net_quantity=(side_area + soffit_area) * count,
        unit="m2",
        wastage_rate=_wastage("formwork", wastage),
        note=f"L={length_m:g}m x {count}ea",
    )


# --------------------------------------------------------------------------
# Rebar
# --------------------------------------------------------------------------
def rebar_unit_weight(diameter_mm: float) -> float:
    """Nominal unit weight in kg/m: d^2 / 162.2."""

    _positive("diameter_mm", diameter_mm)
    return diameter_mm**2 / REBAR_DIVISOR


def rebar_weight(
    diameter_mm: float,
    length_m: float,
    count: int = 1,
    lap_ratio: float = 0.0,
    wastage: float | None = None,
    part: str = "REBAR",
) -> LineItem:
    """Bar weight for straight bars, including lap allowance.

    ``lap_ratio`` (e.g. 0.05 for 5% lap) is applied to the bar length.
    """

    _positive("diameter_mm", diameter_mm)
    _positive("length_m", length_m)
    _non_negative("lap_ratio", lap_ratio)
    if count < 1:
        raise ValueError("count must be >= 1")
    unit_weight = rebar_unit_weight(diameter_mm)
    weight = unit_weight * length_m * (1 + lap_ratio) * count
    return LineItem(
        part=part,
        item="Rebar",
        spec=f"D{diameter_mm:g}",
        net_quantity=weight,
        unit="kg",
        wastage_rate=_wastage("rebar", wastage),
        note=f"L={length_m:g}m x {count}ea, {unit_weight:.3f}kg/m" + (f", lap {lap_ratio * 100:g}%" if lap_ratio else ""),
    )


def rebar_by_spacing(
    length_m: float,
    width_m: float,
    spacing_mm: float,
    diameter_mm: float,
    cover_m: float = 0.04,
    both_directions: bool = True,
    lap_ratio: float = 0.0,
    wastage: float | None = None,
    part: str = "SLAB",
) -> LineItem:
    """Rebar quantity for a rectangular slab from a bar spacing.

    Bars running along ``length_m`` are spaced across ``width_m`` and vice
    versa. Bar count uses ``floor(span / spacing) + 1`` per direction.
    """

    _positive("length_m", length_m)
    _positive("width_m", width_m)
    _positive("spacing_mm", spacing_mm)
    _positive("diameter_mm", diameter_mm)
    _non_negative("cover_m", cover_m)
    _non_negative("lap_ratio", lap_ratio)
    if 2 * cover_m >= min(length_m, width_m):
        raise ValueError("cover leaves no slab width")

    spacing_m = spacing_mm / 1000.0
    inner_length = length_m - 2 * cover_m
    inner_width = width_m - 2 * cover_m

    bars_along_length = math.floor(inner_width / spacing_m) + 1
    bars_along_width = math.floor(inner_length / spacing_m) + 1

    total_length = bars_along_length * length_m
    if both_directions:
        total_length += bars_along_width * width_m

    weight = rebar_unit_weight(diameter_mm) * total_length * (1 + lap_ratio)
    directions = "both ways" if both_directions else "one way"
    return LineItem(
        part=part,
        item="Rebar",
        spec=f"D{diameter_mm:g}@{spacing_mm:g} {directions}",
        net_quantity=weight,
        unit="kg",
        wastage_rate=_wastage("rebar", wastage),
        note=f"{bars_along_length} ea x {length_m:g}m" + (f", {bars_along_width} ea x {width_m:g}m" if both_directions else ""),
    )


# --------------------------------------------------------------------------
# Finishes
# --------------------------------------------------------------------------
def tile_quantity(
    area_m2: float,
    tile_width_mm: float,
    tile_height_mm: float,
    per_box: int | None = None,
    wastage: float | None = None,
    part: str = "TILE",
) -> LineItem:
    """Number of tiles (and boxes) for a given area, wastage included."""

    _positive("area_m2", area_m2)
    _positive("tile_width_mm", tile_width_mm)
    _positive("tile_height_mm", tile_height_mm)
    if per_box is not None and per_box < 1:
        raise ValueError("per_box must be >= 1")
    tile_area = tile_width_mm / 1000.0 * tile_height_mm / 1000.0
    pieces = area_m2 / tile_area
    rate = _wastage("tile", wastage)
    total = _ceil_with_wastage(pieces, rate)
    note = f"{tile_width_mm:g}x{tile_height_mm:g}mm"
    if per_box:
        note += f", {math.ceil(total / per_box)} boxes"
    return LineItem(
        part=part,
        item="Tile",
        spec=f"{tile_width_mm:g}x{tile_height_mm:g}",
        net_quantity=pieces,
        unit="EA",
        wastage_rate=rate,
        note=note,
        round_up=True,
    )


def block_quantity(
    wall_area_m2: float,
    block_width_mm: float = 390.0,
    block_height_mm: float = 190.0,
    wastage: float | None = None,
    part: str = "WALL",
) -> LineItem:
    """Concrete block count for a wall area (nominal block face 390x190)."""

    _positive("wall_area_m2", wall_area_m2)
    _positive("block_width_mm", block_width_mm)
    _positive("block_height_mm", block_height_mm)
    block_area = block_width_mm / 1000.0 * block_height_mm / 1000.0
    pieces = wall_area_m2 / block_area
    return LineItem(
        part=part,
        item="Block",
        spec=f"{block_width_mm:g}x{block_height_mm:g}",
        net_quantity=pieces,
        unit="EA",
        wastage_rate=_wastage("block", wastage),
        note=f"{block_area:.4f} m2/ea",
        round_up=True,
    )


def mortar_volume(
    area_m2: float,
    thickness_mm: float,
    wastage: float | None = None,
    part: str = "MORTAR",
) -> LineItem:
    """Mortar (or screed) volume for a given bed thickness."""

    _positive("area_m2", area_m2)
    _positive("thickness_mm", thickness_mm)
    return LineItem(
        part=part,
        item="Mortar",
        spec=f"t={thickness_mm:g}mm",
        net_quantity=area_m2 * thickness_mm / 1000.0,
        unit="m3",
        wastage_rate=_wastage("mortar", wastage),
        note=f"{area_m2:g}m2",
    )
