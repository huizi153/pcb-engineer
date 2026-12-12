"""Read-only PCB audit. Python 3.10+. JSON to stdout, no external libraries."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import hypot
from pathlib import Path
import sys

from epcb import MIL, decode, num, snapshot, string


def fields(obj, allowed):
    if not isinstance(obj, dict) or set(obj) - set(allowed.split()):
        raise ValueError(f"expected object with fields {allowed}")


def limit(value):
    if num(value) <= 0:
        raise ValueError("limits must be positive")
    return value


def compare(expected, actual, errors):
    """Track net-name differences separately from changed pin groupings."""
    groups = defaultdict(set)
    inverse = defaultdict(set)
    for pad, target in expected.items():
        string(pad)
        string(target, True)
        if pad not in actual:
            errors.append(f"missing pad {pad}")
            continue
        net = actual[pad]
        if net != target:
            errors.append(f"{pad}: expected {target or 'NC'}, got {net or 'NC'}")
        if net and target:
            groups[target].add(net)
            inverse[net].add(target)
    for data, label in ((groups, "logical split"), (inverse, "logical merge")):
        for n, nets in data.items():
            if len(nets) > 1:
                errors.append(f"{label} {n}: {sorted(nets)}")


def audit(board, intent=None, require_live=False):
    if board["schema"] != "pcb-review/1" or board["source"] not in ("saved", "live"):
        raise ValueError("unsupported board input")
    string(board["uuid"])
    parts = board["parts"]
    if not isinstance(parts, dict) or not parts:
        raise ValueError("no components; verify target document, variant or blank PCB")
    if not isinstance(board["issues"], list):
        raise ValueError("invalid issues")
    errors, unknown, notes = [], list(board["issues"]), []
    pads, centers = {}, {}
    checks = {}
    for ref, part in parts.items():
        if "?" in string(ref) or "." in ref:
            raise ValueError(f"unresolved or ambiguous designator {ref}")
        if not part["pads"]:
            unknown.append(f"{ref}: no component pads, review mechanical status")
        x, y = num(part["x"]), num(part["y"])
        key = (part["layer"], x, y)
        if key in centers:
            notes.append(f"same origin and side: {ref}, {centers[key]}")
        centers[key] = ref
        for number, net in part["pads"]:
            if not string(number, True):
                if net:
                    unknown.append(f"{ref}: unnumbered connected pad")
                continue
            pin = f"{ref}.{number}"
            if pin in pads and net != pads[pin]:
                errors.append(f"conflicting nets on repeated pad {pin}")
            pads[pin] = string(net, True)
    if not pads or not any(pads.values()):
        raise ValueError("no named component connections")
    nets = Counter(v for v in pads.values() if v)
    singleton = sorted(n for n, count in nets.items() if count == 1)
    if singleton:
        notes.append(f"single numbered pin on {singleton}; inspect test points or omissions")
    intent_data = {} if intent is None else intent
    fields(intent_data, "source uuid scope pins parts min_width_mil min_drill_mil min_ring_mil max_center_mm")
    rules = intent_data.get("min_width_mil", {})
    if not isinstance(rules, dict):
        raise ValueError("min_width_mil must map nets to mil")
    for n, v in rules.items():
        string(n)
        limit(v)
    stats = defaultdict(lambda: {"length_mm": 0, "segments": 0, "min_width_mil": None})
    for i, (n, layer, width, x, y, u, v) in enumerate(board["lines"]):
        string(n, True)
        width = limit(width)
        length = hypot(num(u)-num(x), num(v)-num(y))
        if not length or not n:
            notes.append(f"line {i}: zero length or no net")
        item = stats[n]
        item["length_mm"] += length*MIL
        item["segments"] += 1
        item["min_width_mil"] = min(width, item["min_width_mil"] or width)
        minimum = max(rules.get("*", 0), rules.get(n, 0))
        if width < minimum - 1e-7:
            errors.append(f"{n} L{layer} at ({x},{y}) mil: width {width} < {minimum} mil")
    for item in stats.values():
        item["length_mm"] = round(item["length_mm"], 3)
    for n in rules:
        if (n == "*" and not stats) or (n != "*" and n not in stats):
            unknown.append(f"no measured LINE for width rule {n}")
    min_drill, min_ring = [limit(intent_data[k]) if k in intent_data else 0
                           for k in ("min_drill_mil", "min_ring_mil")]
    for i, (n, hole, diameter) in enumerate(board["vias"]):
        ring = (limit(diameter)-limit(hole))/2
        if hole < min_drill-1e-7 or ring <= 0 or ring < min_ring-1e-7:
            errors.append(f"{n} via {i}: drill {hole}, nominal ring {ring:g} mil")
    if intent is not None:
        string(intent["source"])
        if "uuid" in intent and intent["uuid"] != board["uuid"]:
            raise ValueError("intent targets a different PCB UUID")
        expected = intent["pins"]
        if not isinstance(expected, dict) or not expected or intent["scope"] not in ("full", "subset"):
            raise ValueError("specify full or subset and a non-empty pins map")
        compare(expected, pads, errors)
        extra = sorted(set(pads)-set(expected))
        if intent["scope"] == "full" and extra:
            errors.append(f"unexpected pads {extra}")
        elif intent["scope"] == "subset" and extra:
            notes.append(f"{len(extra)} unchecked numbered pads, first 20: {extra[:20]}")
        checks["intent"] = dict(source=intent["source"], scope=intent["scope"],
                                compared=len(pads.keys() & expected.keys()), expected=len(expected))
        for ref, attrs in intent.get("parts", {}).items():
            fields(attrs, "supplier mpn footprint value layer")
            if ref not in parts:
                errors.append(f"missing component {ref}")
                continue
            for k, v in attrs.items():
                if v in ("", None) or isinstance(v, bool):
                    raise ValueError(f"empty expectation {ref}.{k}")
                found = parts[ref].get(k)
                if found in ("", None):
                    unknown.append(f"{ref}.{k} unavailable")
                elif v != found:
                    errors.append(f"{ref}.{k}: expected {v}, got {found}")
        for a, b, mm in intent.get("max_center_mm", []):
            if a == b:
                raise ValueError("distance requires different components")
            p, q = parts[a], parts[b]
            d = MIL*hypot(p["x"]-q["x"], p["y"]-q["y"])
            if d > limit(mm)+1e-7:
                errors.append(f"{a} to {b} origin distance {d:.3f} > {mm} mm")
    else:
        checks["intent"] = "not checked"
    live = board.get("live") if board["source"] == "live" else None
    if live is None:
        checks["editor"] = "not checked"
        if require_live:
            unknown.append("live DRC and ratlines required, unavailable")
    else:
        checks["editor"] = live
        for k in ("ratlines", "violations", "failed"):
            if type(live.get(k)) is not int or live[k] < 0:
                unknown.append(f"{k} unavailable")
            elif live[k]:
                errors.append(f"{k}: {live[k]}")
        if live.get("active") is not True or live.get("state") != "passed" or not live.get("rules"):
            unknown.append("ratline calculation inactive or DRC not confirmed under named rules")
    if require_live and live is not None and (not live.get("checkedAt") or not board.get("project")):
        unknown.append("missing editor project identity or DRC timestamp")
    if not board["lines"]:
        notes.append("no straight copper traces; inspect routing and copper fills")
    return dict(result="findings" if errors else "incomplete" if unknown else "no_findings_in_scope",
                title=board.get("title"), uuid=board["uuid"], source=board["source"],
                editor_version=board.get("editor"), extent_mm=board.get("extent_mm"),
                counts=dict(components=len(parts), numbered_pins=len(pads), nets=len(nets),
                            lines=len(board["lines"]), vias=len(board["vias"]), pours=board.get("pours")),
                checked=checks, errors=errors, unresolved=unknown, review=notes,
                line_stats=dict(stats), limits="LINE only. No inference of copper continuity, ERC, function or manufacturability.")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("board", type=Path, help="saved .epcb2 or live PCB JSON")
    inputs = ap.add_mutually_exclusive_group()
    inputs.add_argument("--intent", type=Path, help="independently derived electrical requirements JSON")
    inputs.add_argument("--netlist", type=Path, help="Protel2 text, listed pins only")
    ap.add_argument("--require-live", action="store_true", help="fail closed without live checks")
    ap.add_argument("--detail", action="store_true", help="include parts and pad mappings")
    args = ap.parse_args()
    try:
        raw = args.board.read_bytes()
        if args.board.suffix.lower() == ".epcb2":
            board = snapshot(raw)
        else:
            board = decode(raw.decode("utf-8-sig"))
            if "ok" in board:
                if board["ok"] is not True:
                    raise ValueError("editor call failed")
                board = board.get("data", board.get("value"))
            if board["source"] != "live":
                raise ValueError("expected live editor export")
        spec_path = args.intent or args.netlist
        spec = spec_path.read_bytes() if spec_path else None
        if args.netlist:
            from netlist import convert
            intent = convert(spec.decode("utf-8-sig"), spec_path.name)
        else:
            intent = decode(spec.decode("utf-8-sig")) if spec is not None else None
        if spec is not None and not isinstance(intent, dict):
            raise ValueError("intent must be a JSON object")
        report = audit(board, intent, args.require_live)
        report["input_sha256"] = hashlib.sha256(raw).hexdigest()
        if spec is not None:
            report["intent_sha256"] = hashlib.sha256(spec).hexdigest()
        if args.detail:
            report["parts"] = board["parts"]
        print(json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False))
        return 1 if report["errors"] or report["unresolved"] else 0
    except (OSError, TypeError, ValueError, KeyError, IndexError, AttributeError, OverflowError) as e:
        print(json.dumps({"result": "invalid_input", "reason": str(e)}, ensure_ascii=False))
        return 2


if __name__ == "__main__":
    sys.exit(main())
