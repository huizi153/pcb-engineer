"""Convert a Protel2 parenthesis netlist to a scoped pin map for review.py."""
import argparse
import json
from pathlib import Path
import sys


def convert(text, source):
    mode = None
    net = None
    count = 0
    pins, nets = {}, set()
    for i, line in enumerate(text.splitlines(), 1):
        t = line.strip()
        if not t:
            continue
        if t in ("[", "(") and mode is None:
            mode, net, count = t, None, 0
        elif mode == "[" and t == "]":
            mode = None
        elif mode == "(" and t == ")":
            if count == 0:
                raise ValueError(f"line {i}: empty net")
            mode = None
        elif t in ("(", ")", "[", "]") or mode is None:
            raise ValueError(f"line {i}: unexpected block or unsupported format")
        elif mode == "[":
            continue
        elif net is None:
            if t in nets:
                raise ValueError(f"line {i}: repeated net {t}")
            net = t
            nets.add(net)
        else:
            if t.count("-") != 1 or "." in t or any(c.isspace() for c in t):
                raise ValueError(f"line {i}: expected unambiguous Ref-Pad")
            ref, pad = t.split("-")
            pin = f"{ref}.{pad}"
            if not ref or not pad or "?" in ref or pin in pins:
                raise ValueError(f"line {i}: duplicate or invalid {pin}")
            pins[pin] = net
            count += 1
    if mode or not pins:
        raise ValueError("unterminated or empty netlist")
    return dict(source=source, scope="subset", pins=pins)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        result = convert(args.file.read_text(encoding="utf-8-sig"), args.file.name)
    except (OSError, ValueError) as exc:
        sys.exit(f"invalid input: {exc}")
    print(json.dumps(result, ensure_ascii=True, indent=2))
