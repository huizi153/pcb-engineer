"""Cross-check normalized purchase and placement CSVs with an EPRJ3 board."""
import argparse
import csv
from decimal import Decimal
import json
from pathlib import Path
import sys
from epcb import snapshot, string


def read_csv(path, required):
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f, strict=True)
        names = reader.fieldnames or []
        if len(names) != len(set(names)) or not set(required.split()) <= set(names):
            raise ValueError(f"{path.name}: need distinct headers including {required}")
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"{path.name}: malformed row {reader.line_num}")
            yield {k: v.strip() for k, v in row.items()}


def check(parts, bom, cpl, dnp, hand, frame=None):
    if not parts or not set(parts)-dnp:
        raise ValueError("empty board or no fitted parts")
    if (dnp | hand) - set(parts) or dnp & hand:
        raise ValueError("unknown or conflicting DNP / hand references")
    errors, unresolved = [], []
    purchased, placed = set(), set()
    for row in bom:
        refs = [string(x.strip()) for x in row["Designator"].split(",")]
        if len(refs) != int(row["Quantity"]):
            errors.append(f"{refs}: quantity mismatch")
        for ref in refs:
            if ref in purchased:
                errors.append(f"duplicate BOM {ref}")
            purchased.add(ref)
            if ref not in parts:
                continue
            if not row["Supplier"] or not parts[ref].get("supplier"):
                unresolved.append(f"{ref}: missing supplier part code")
            elif row["Supplier"] != parts[ref]["supplier"]:
                errors.append(f"{ref}: BOM supplier {row['Supplier']}, PCB {parts[ref]['supplier']}")
            for col, key in [("MPN", "mpn"), ("Footprint", "footprint")]:
                if row.get(col):
                    if not parts[ref].get(key):
                        unresolved.append(f"{ref}: no PCB {col}")
                    elif row[col] != parts[ref][key]:
                        errors.append(f"{ref}: BOM {col} {row[col]}, PCB {parts[ref][key]}")
    for row in cpl:
        ref = string(row["Designator"])
        if ref in placed:
            errors.append(f"duplicate placement {ref}")
        placed.add(ref)
        if not all(Decimal(row[x]).is_finite() for x in ("X_mm", "Y_mm", "Rotation_deg")):
            raise ValueError(f"{ref}: non-finite placement")
        if row["Side"] not in ("Top", "Bottom"):
            raise ValueError(f"{ref}: unknown side")
        if ref in parts and parts[ref]["layer"] != {"Top": 1, "Bottom": 2}[row["Side"]]:
            errors.append(f"{ref}: CPL {row['Side']}, PCB layer {parts[ref]['layer']}")
        if frame and ref in parts:
            xy_tol, deg_tol = frame
            for col, key in (("X_mm", "x"), ("Y_mm", "y")):
                expected = Decimal(str(parts[ref][key]))*Decimal("0.0254")
                if abs(Decimal(row[col])-expected) > xy_tol:
                    errors.append(f"{ref}: CPL {col} {row[col]}, PCB {expected} mm")
            angle = Decimal(str(parts[ref]["angle"]))
            delta = abs(Decimal(row["Rotation_deg"])-angle) % 360
            if min(delta, 360-delta) > deg_tol:
                errors.append(f"{ref}: CPL rotation {row['Rotation_deg']}, PCB {angle} deg")
    for name, expected, found in (("BOM", set(parts)-dnp, purchased),
                                  ("CPL", set(parts)-dnp-hand, placed)):
        for ref in sorted(expected-found):
            errors.append(f"missing {name} {ref}")
        for ref in sorted(found-expected):
            errors.append(f"unexpected {name} {ref}")
    return dict(errors=errors, unresolved=unresolved, purchased=len(purchased), placed=len(placed),
                dnp=sorted(dnp), hand=sorted(hand),
                coordinate_check=("same frame, per-axis mm and angle tolerances " + str(list(map(str, frame)))
                                  if frame else "finite numbers only"),
                limits="Confirm origin, rotation, polarity, fit and manufacturing preview.")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for arg in ("board", "bom", "cpl"):
        ap.add_argument(arg, type=Path)
    ap.add_argument("--dnp", nargs="+", default=[])
    ap.add_argument("--hand", nargs="+", default=[])
    ap.add_argument("--same-frame", nargs=2, metavar=("MM", "DEGREES"),
                    help="compare only if placement datum, units, component origin and angles agree")
    args = ap.parse_args()
    try:
        frame = tuple(map(Decimal, args.same_frame)) if args.same_frame else None
        if frame and (any(not x.is_finite() or x < 0 for x in frame) or frame[1] >= 180):
            raise ValueError("invalid same-frame tolerances")
        board = snapshot(args.board.read_bytes())
        result = check(board["parts"], read_csv(args.bom, "Designator Quantity Supplier"),
                       read_csv(args.cpl, "Designator Side X_mm Y_mm Rotation_deg"),
                       set(args.dnp), set(args.hand), frame)
        result["unresolved"].extend(board["issues"])
        print(json.dumps(result, ensure_ascii=False, indent=2))
        sys.exit(int(bool(result["errors"] or result["unresolved"])))
    except (OSError, KeyError, ValueError, TypeError, AttributeError, IndexError,
            ArithmeticError, csv.Error) as e:
        print(json.dumps({"result": "invalid_input", "reason": str(e)}))
        sys.exit(2)
