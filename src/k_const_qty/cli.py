"""CLI for k_const_qty.

Examples
--------
    python -m k_const_qty demo
    python -m k_const_qty slab --length 12 --width 8.4 --thickness 150 --openings 3.6 --formwork
    python -m k_const_qty column --width 400 --depth 400 --height 3.2 --count 8
    python -m k_const_qty rebar --diameter 13 --length 8 --count 40 --lap 0.05
    python -m k_const_qty tile --area 96 --tile 600x600 --per-box 4
    python -m k_const_qty demo --format csv --out quantities.csv
"""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from . import __version__
from .calculator import (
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
    rebar_weight,
    tile_quantity,
)


def _parse_size(text: str) -> tuple[float, float]:
    parts = text.lower().replace(" ", "").split("x")
    if len(parts) != 2:
        raise argparse.ArgumentTypeError("size must look like 600x600")
    try:
        width, height = float(parts[0]), float(parts[1])
    except ValueError as exc:
        raise argparse.ArgumentTypeError("size must look like 600x600") from exc
    if width <= 0 or height <= 0:
        raise argparse.ArgumentTypeError("size values must be positive")
    return width, height


def _render(book: QuantityBook, fmt: str) -> str:
    if fmt == "csv":
        return book.to_csv()
    if fmt == "json":
        rows = [
            {
                "no": i,
                "part": item.part,
                "item": item.item,
                "spec": item.spec,
                "net_quantity": round(item.net_quantity, 4),
                "wastage_rate": item.wastage_rate,
                "total_quantity": round(item.total_quantity, 4),
                "unit": item.unit,
                "note": item.note,
            }
            for i, item in enumerate(book.items, start=1)
        ]
        return json.dumps(
            {"title": book.title, "items": rows, "totals": book.totals()},
            indent=2,
            ensure_ascii=False,
        )
    return book.to_markdown()


def _emit(book: QuantityBook, args: argparse.Namespace) -> int:
    text = _render(book, args.format)
    if args.out:
        encoding = "utf-8-sig" if args.format == "csv" else "utf-8"
        with open(args.out, "w", encoding=encoding) as handle:
            handle.write(text)
        print(f"written: {args.out}")
    else:
        print(text)
    return 0


def _add_output_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--format", choices=["md", "csv", "json"], default="md", help="output format (default: md)")
    parser.add_argument("--out", help="write the result to this file instead of stdout")


def _demo_book() -> QuantityBook:
    book = QuantityBook(title="Demo take-off - one typical floor (example only)")
    slab_length, slab_width, slab_thickness = 12.0, 8.4, 150.0
    openings = 3.6

    book.add(concrete_slab(slab_length, slab_width, slab_thickness, openings_m2=openings, part="SLAB"))
    book.add(formwork_slab(slab_length, slab_width, openings_m2=openings, part="SLAB"))
    book.add(rebar_by_spacing(slab_length, slab_width, spacing_mm=200, diameter_mm=13, part="SLAB"))

    book.add(concrete_column(400, 400, 3.2, count=8, part="COLUMN"))
    book.add(formwork_column(400, 400, 3.2, count=8, part="COLUMN"))

    book.add(concrete_beam(300, 650, 12.0, count=6, slab_thickness_mm=slab_thickness, part="BEAM"))
    book.add(formwork_beam(300, 650, 12.0, count=6, slab_thickness_mm=slab_thickness, part="BEAM"))

    book.add(concrete_wall(24.0, 3.2, 200, openings_m2=5.4, part="WALL"))
    book.add(formwork_wall(24.0, 3.2, openings_m2=5.4, part="WALL"))

    book.add(concrete_footing(2.0, 2.0, 500, count=8, part="FOOTING"))

    book.add(tile_quantity(96.0, 600, 600, per_box=4, part="FINISH"))
    book.add(mortar_volume(96.0, 30, part="FINISH"))
    book.add(block_quantity(58.0 + 5.4, part="WALL"))
    return book


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="k-const-qty",
        description="Quantity take-off and wastage calculator for Korean building sites.",
        epilog="Wastage defaults are field-typical values; confirm them against the project spec.",
    )
    parser.add_argument("--version", action="version", version=f"k-const-qty {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="print a worked example take-off")
    _add_output_args(demo)

    slab = sub.add_parser("slab", help="slab concrete (and optional formwork/rebar)")
    slab.add_argument("--length", type=float, required=True, help="slab length in m")
    slab.add_argument("--width", type=float, required=True, help="slab width in m")
    slab.add_argument("--thickness", type=float, required=True, help="slab thickness in mm")
    slab.add_argument("--openings", type=float, default=0.0, help="total opening area in m2")
    slab.add_argument("--count", type=int, default=1, help="number of identical slabs")
    slab.add_argument("--formwork", action="store_true", help="also add soffit formwork")
    slab.add_argument("--rebar", action="store_true", help="also add D13@200 both-ways rebar")
    _add_output_args(slab)

    wall = sub.add_parser("wall", help="wall concrete (and optional formwork)")
    wall.add_argument("--length", type=float, required=True, help="wall length in m")
    wall.add_argument("--height", type=float, required=True, help="wall height in m")
    wall.add_argument("--thickness", type=float, required=True, help="wall thickness in mm")
    wall.add_argument("--openings", type=float, default=0.0, help="total opening area in m2")
    wall.add_argument("--count", type=int, default=1, help="number of identical walls")
    wall.add_argument("--faces", type=int, choices=[1, 2], default=2, help="formwork faces")
    wall.add_argument("--formwork", action="store_true", help="also add wall formwork")
    _add_output_args(wall)

    column = sub.add_parser("column", help="column concrete (and optional formwork)")
    column.add_argument("--width", type=float, required=True, help="section width in mm")
    column.add_argument("--depth", type=float, required=True, help="section depth in mm")
    column.add_argument("--height", type=float, required=True, help="column height in m")
    column.add_argument("--count", type=int, default=1, help="number of columns")
    column.add_argument("--formwork", action="store_true", help="also add column formwork")
    _add_output_args(column)

    beam = sub.add_parser("beam", help="beam concrete (and optional formwork)")
    beam.add_argument("--width", type=float, required=True, help="beam width in mm")
    beam.add_argument("--depth", type=float, required=True, help="beam depth in mm")
    beam.add_argument("--length", type=float, required=True, help="beam length in m")
    beam.add_argument("--slab-thickness", type=float, default=0.0, help="slab thickness to deduct in mm")
    beam.add_argument("--count", type=int, default=1, help="number of beams")
    beam.add_argument("--formwork", action="store_true", help="also add beam formwork")
    _add_output_args(beam)

    footing = sub.add_parser("footing", help="pad footing concrete")
    footing.add_argument("--length", type=float, required=True, help="footing length in m")
    footing.add_argument("--width", type=float, required=True, help="footing width in m")
    footing.add_argument("--depth", type=float, required=True, help="footing depth in mm")
    footing.add_argument("--count", type=int, default=1, help="number of footings")
    _add_output_args(footing)

    rebar = sub.add_parser("rebar", help="rebar weight for straight bars")
    rebar.add_argument("--diameter", type=float, required=True, help="nominal diameter in mm (e.g. 13)")
    rebar.add_argument("--length", type=float, required=True, help="bar length in m")
    rebar.add_argument("--count", type=int, default=1, help="number of bars")
    rebar.add_argument("--lap", type=float, default=0.0, help="lap ratio, e.g. 0.05 for 5%%")
    _add_output_args(rebar)

    tile = sub.add_parser("tile", help="tile count and box count")
    tile.add_argument("--area", type=float, required=True, help="finish area in m2")
    tile.add_argument("--tile", type=_parse_size, required=True, help="tile size in mm, e.g. 600x600")
    tile.add_argument("--per-box", type=int, help="tiles per box")
    _add_output_args(tile)

    block = sub.add_parser("block", help="concrete block count")
    block.add_argument("--area", type=float, required=True, help="wall area in m2")
    block.add_argument("--block", type=_parse_size, default=(390.0, 190.0), help="block face in mm (default 390x190)")
    _add_output_args(block)

    mortar = sub.add_parser("mortar", help="mortar/screed volume")
    mortar.add_argument("--area", type=float, required=True, help="area in m2")
    mortar.add_argument("--thickness", type=float, required=True, help="bed thickness in mm")
    _add_output_args(mortar)

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "demo":
        return _emit(_demo_book(), args)

    book = QuantityBook(title=f"Take-off: {args.command}")

    if args.command == "slab":
        book.add(concrete_slab(args.length, args.width, args.thickness, openings_m2=args.openings, count=args.count))
        if args.formwork:
            book.add(formwork_slab(args.length, args.width, openings_m2=args.openings, count=args.count))
        if args.rebar:
            book.add(rebar_by_spacing(args.length, args.width, spacing_mm=200, diameter_mm=13))
    elif args.command == "wall":
        book.add(concrete_wall(args.length, args.height, args.thickness, openings_m2=args.openings, count=args.count))
        if args.formwork:
            book.add(formwork_wall(args.length, args.height, openings_m2=args.openings, faces=args.faces, count=args.count))
    elif args.command == "column":
        book.add(concrete_column(args.width, args.depth, args.height, count=args.count))
        if args.formwork:
            book.add(formwork_column(args.width, args.depth, args.height, count=args.count))
    elif args.command == "beam":
        book.add(
            concrete_beam(
                args.width, args.depth, args.length, count=args.count, slab_thickness_mm=args.slab_thickness
            )
        )
        if args.formwork:
            book.add(
                formwork_beam(
                    args.width, args.depth, args.length, count=args.count, slab_thickness_mm=args.slab_thickness
                )
            )
    elif args.command == "footing":
        book.add(concrete_footing(args.length, args.width, args.depth, count=args.count))
    elif args.command == "rebar":
        book.add(rebar_weight(args.diameter, args.length, count=args.count, lap_ratio=args.lap))
    elif args.command == "tile":
        width, height = args.tile
        book.add(tile_quantity(args.area, width, height, per_box=args.per_box))
    elif args.command == "block":
        width, height = args.block
        book.add(block_quantity(args.area, width, height))
    elif args.command == "mortar":
        book.add(mortar_volume(args.area, args.thickness))
    else:  # pragma: no cover - argparse enforces the choices
        print(f"unknown command: {args.command}", file=sys.stderr)
        return 2

    return _emit(book, args)


if __name__ == "__main__":
    raise SystemExit(main())
