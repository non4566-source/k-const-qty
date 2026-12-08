# k-const-qty · 건축 물량산출 & 할증 계산기

[![CI](https://github.com/non4566-source/k-const-qty/actions/workflows/ci.yml/badge.svg)](https://github.com/non4566-source/k-const-qty/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

한국 건축 현장에서 자주 다시 계산하는 물량을 **한 줄 명령**으로 뽑는 경량
Python 라이브러리/CLI입니다. 콘크리트 체적, 거푸집 면적, 철근 중량, 타일·블록
수량, 몰탈 체적을 부위별로 집계하고 할증률을 적용해 **마크다운·CSV·JSON**으로
출력합니다.

의존성 없음(Python 3.10+), 설치 후 오프라인으로 바로 실행됩니다.

> 계산식은 일반적인 기하 공식이고, 기본 할증률은 **현장 관행값**입니다.
> 법정·품셈 기준이 아니므로 발주·시공 전에 프로젝트 시방서와 적산 기준을
> 반드시 확인하세요. 구조 검토나 배근 설계를 대체하지 않습니다.

## 설치

```bash
git clone https://github.com/non4566-source/k-const-qty.git
cd k-const-qty
python -m pip install -e ".[dev]"
```

## 바로 실행해 보기

```bash
python -m k_const_qty demo
```

표준층 하나를 예로 콘크리트·거푸집·철근·타일·몰탈·블록을 한 장의 집계표로
출력합니다.

```text
| No | Part | Item | Spec | Net | Wastage | Total | Unit | Note |
|---:|---|---|---|---:|---:|---:|---:|---|
| 1 | SLAB | Concrete | SLAB t=150mm | 14.580 | 3% | 15.017 | m3 | 12x8.4m, openings 3.6m2 |
| 2 | SLAB | Formwork | SLAB soffit | 97.20 | 5% | 102.06 | m2 | 12x8.4m, openings 3.6m2 |
| 3 | SLAB | Rebar | D13@200 both ways | 1,050.3 | 3% | 1,081.8 | kg | 42 ea x 12m, 60 ea x 8.4m |
...
**Totals**
- 64.717 m3
- 393.29 m2
- 1,081.8 kg
- 1,162 EA
```

## CLI

```bash
# 슬래브 콘크리트 + 거푸집 + 철근
python -m k_const_qty slab --length 12 --width 8.4 --thickness 150 \
    --openings 3.6 --formwork --rebar

# 벽체 (양면 거푸집)
python -m k_const_qty wall --length 24 --height 3.2 --thickness 200 \
    --openings 5.4 --formwork

# 기둥 8개
python -m k_const_qty column --width 400 --depth 400 --height 3.2 --count 8

# 보 (슬래브 두께만큼 깊이 차감)
python -m k_const_qty beam --width 300 --depth 650 --length 12 \
    --slab-thickness 150 --count 6 --formwork

# 독립기초 8개
python -m k_const_qty footing --length 2 --width 2 --depth 500 --count 8

# 철근 중량 (D13, 8m, 40본, 겹침 5%)
python -m k_const_qty rebar --diameter 13 --length 8 --count 40 --lap 0.05

# 타일 수량 + 박스 수
python -m k_const_qty tile --area 96 --tile 600x600 --per-box 4

# 블록 (기본 390x190)
python -m k_const_qty block --area 63.4

# 몰탈 (t=30mm)
python -m k_const_qty mortar --area 96 --thickness 30

# 파일로 저장
python -m k_const_qty demo --format csv --out quantities.csv
python -m k_const_qty demo --format json --out quantities.json
```

`--format` 은 `md`(기본) · `csv` · `json` 입니다. CSV는 Excel에서 바로 열리도록
UTF-8 BOM으로 저장됩니다.

## 파이썬에서 사용

```python
from k_const_qty import QuantityBook, concrete_slab, formwork_slab, rebar_by_spacing

book = QuantityBook(title="3층 골조 물량")
book.add(concrete_slab(12.0, 8.4, 150, openings_m2=3.6, part="SLAB"))
book.add(formwork_slab(12.0, 8.4, openings_m2=3.6, part="SLAB"))
book.add(rebar_by_spacing(12.0, 8.4, spacing_mm=200, diameter_mm=13, part="SLAB"))

print(book.to_markdown())
book.write_csv("3f_quantities.csv")
print(book.totals())        # {'m3': ..., 'm2': ..., 'kg': ...}
```

부위(part)와 할증률은 인자로 바꿀 수 있습니다.

```python
item = concrete_slab(12.0, 8.4, 150, openings_m2=3.6, wastage=0.05)  # 콘크리트 할증 5%
print(item.net_quantity, item.total_quantity)
```

## 계산식

| 항목 | 함수 | 계산 |
| --- | --- | --- |
| 슬래브 콘크리트 | `concrete_slab` | (장변 × 단변 − 개구부) × 두께/1000 × 수량 |
| 벽체 콘크리트 | `concrete_wall` | (길이 × 높이 − 개구부) × 두께/1000 × 수량 |
| 기둥 콘크리트 | `concrete_column` | (W/1000 × D/1000) × 높이 × 수량 |
| 보 콘크리트 | `concrete_beam` | (W/1000) × (D − 슬래브두께)/1000 × 길이 × 수량 |
| 독립기초 | `concrete_footing` | L × W × D/1000 × 수량 |
| 슬래브 거푸집 | `formwork_slab` | (장변 × 단변 − 개구부) × 수량 (밑면) |
| 벽체 거푸집 | `formwork_wall` | (길이 × 높이 − 개구부) × 면수 × 수량 |
| 기둥 거푸집 | `formwork_column` | 2 × (W + D)/1000 × 높이 × 수량 |
| 보 거푸집 | `formwork_beam` | (2 × 유효춤 + 폭)/1000 × 길이 × 수량 |
| 철근 중량 | `rebar_weight` | d²/162.2 (kg/m) × 길이 × (1+겹침률) × 본수 |
| 배근 간격 철근 | `rebar_by_spacing` | 방향별 `floor(내부치수/간격)+1` 본 × 길이 합계 |
| 타일 | `tile_quantity` | 면적 ÷ 장 면적 → 할증 후 **올림** |
| 블록 | `block_quantity` | 면적 ÷ 0.39×0.19 → 할증 후 **올림** |
| 몰탈 | `mortar_volume` | 면적 × 두께/1000 |

철근 단위중량은 KS 규격의 공칭값 `d²/162.2` (kg/m)를 사용합니다(D13 ≈ 1.042 kg/m).

## 기본 할증률

| 재료 | 키 | 기본값 |
| --- | --- | --- |
| 콘크리트 | `concrete` | 3% |
| 거푸집 | `formwork` | 5% |
| 철근 | `rebar` | 3% |
| 타일 | `tile` | 5% |
| 블록 | `block` | 3% |
| 몰탈 | `mortar` | 10% |

`DEFAULT_WASTAGE` 딕셔너리를 직접 수정하거나, 각 함수의 `wastage=` 인자로
개별 조정할 수 있습니다. **현장·발주처 기준이 우선입니다.**

## English summary

`k-const-qty` is a dependency-free quantity take-off and wastage calculator for
Korean building construction. It computes concrete volume, formwork contact
area, rebar weight (`d²/162.2` kg/m), tile/block counts and mortar volume per
part, applies field-typical wastage rates, and exports a Markdown, CSV or JSON
take-off sheet.

```bash
python -m k_const_qty demo
python -m k_const_qty slab --length 12 --width 8.4 --thickness 150 --formwork --rebar
python -m k_const_qty rebar --diameter 13 --length 8 --count 40 --lap 0.05
```

Formulas are standard geometry; default wastage rates are field practice, not a
code requirement. Always confirm against the project specification. This tool
does not replace structural design or bar-scheduling review.

## License

MIT © 2026 non4566-source
