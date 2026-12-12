"""Read a single saved EPRJ3 PCB. No EDA process, network, writes or shell calls."""
from collections import defaultdict
import hashlib
import json
import math

MIL = 0.0254


def unique_pairs(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key: {key}")
        obj[key] = value
    return obj


def decode(text):
    def reject(token):
        raise ValueError(f"not finite: {token}")
    return json.loads(text, object_pairs_hook=unique_pairs, parse_constant=reject)


def num(v):
    if type(v) not in (float, int) or not math.isfinite(v):
        raise ValueError(f"invalid number: {v!r}")
    return v


def string(v, blank=False):
    if not isinstance(v, str) or (not blank and not v.strip()) or v != v.strip():
        raise ValueError(f"invalid string: {v!r}")
    return v


def documents(raw):
    """Scope identity by document. Local footprint IDs can repeat between libraries."""
    docs = {}
    doc = None
    reader = json.JSONDecoder(object_pairs_hook=unique_pairs)
    wanted = {"META", "COMPONENT", "ATTR", "PAD", "PAD_NET", "VIA", "LINE",
              "POLY", "POUR", "POURED", "ARC", "FILL", "REGION", "NET"}
    for no, s in enumerate(raw.decode("utf-8-sig").split("\n"), 1):
        s = s.strip()
        if not s:
            continue
        try:
            h, offset = reader.raw_decode(s)
            if s[offset:offset+2] != "||":
                raise ValueError("missing record separator")
            k = h["type"]
            data = s[offset+2:].removesuffix("|")
            if k == "DOCHEAD":
                d = decode(data)
                key = d["docType"], string(d["uuid"])
                if key in docs:
                    raise ValueError(f"duplicate document {key}")
                doc = docs[key] = defaultdict(dict)
                doc["header"] = d
            elif doc is None:
                raise ValueError("missing DOCHEAD")
            elif k in wanted and key[0] in ("PCB", "DEVICE", "FOOTPRINT"):
                uid = string(h["id"])
                if not data:
                    doc[k].pop(uid, None)
                    continue
                value = decode(data)
                if not isinstance(value, dict):
                    raise ValueError("expected record object")
                doc[k][uid] = value
        except (KeyError, ValueError, TypeError) as e:
            raise ValueError(f"record {no}: {e}") from e
    return docs


def bounds(board):
    # Only give dimensions for one closed, straight-edged polyline.
    paths = [a["path"] for a in board["POLY"].values() if a["layerId"] == 11]
    if len(paths) != 1 or any(a.get("layerId") == 11 for k in ("LINE", "ARC")
                              for a in board[k].values()):
        return None
    p = paths[0]
    if len(p) < 9 or p[2] != "L" or any(isinstance(x, str) and x != "L" for x in p):
        return None
    coords = [num(x) for x in p if x != "L"]
    if len(coords) % 2 or coords[:2] != coords[-2:]:
        return None
    return [round((max(a)-min(a))*MIL, 5) for a in (coords[::2], coords[1::2])]


def snapshot(raw):
    docs = documents(raw)
    boards = [d for (kind, _), d in docs.items() if kind == "PCB"]
    if len(boards) != 1:
        raise ValueError("select one .epcb2 containing exactly one PCB")
    b = boards[0]
    attrs, pins = defaultdict(dict), defaultdict(dict)
    issues = []
    for a in b["ATTR"].values():
        parent, key = a.get("parentId"), a["key"]
        if parent in b["COMPONENT"]:
            if key in attrs[parent] and a["value"] != attrs[parent][key]:
                raise ValueError(f"conflicting component attribute {parent} {key}")
            attrs[parent][key] = a["value"]
    for key, a in b["PAD_NET"].items():
        kind, parent, number, local = decode(key)
        if kind != "PAD_NET" or parent not in b["COMPONENT"]:
            raise ValueError(f"orphan pad mapping {key}")
        pad_key = string(number, True), string(local, True)
        if pad_key in pins[parent]:
            raise ValueError(f"duplicate pad mapping {key}")
        pins[parent][pad_key] = string(a["padNet"], True)
    parts = {}
    for uid, c in b["COMPONENT"].items():
        a = attrs[uid]
        ref = string(a.get("Designator"))
        if ref in parts or "?" in ref:
            raise ValueError(f"duplicate or unresolved designator {ref}")
        fp = docs.get(("FOOTPRINT", a.get("Footprint")))
        dev = docs.get(("DEVICE", a.get("Device")))
        def meta(d):
            return d["META"].get("META", {}) if d else {}
        props = {**meta(dev).get("attributes", {}), **a}
        if not fp or not fp["PAD"]:
            issues.append(f"{ref}: footprint pads unavailable")
        if c.get("pinSwap") or c.get("footprintPrimitives") is False:
            issues.append(f"{ref}: check swapped or overridden footprint manually")
        actual = []
        for (n, local), net in pins[uid].items():
            if fp and local and (local not in fp["PAD"] or str(fp["PAD"][local]["num"]) != n):
                issues.append(f"{ref}.{n}: footprint pad id {local} mismatch")
            actual.append([n, net])
        if fp:
            for local, pad in fp["PAD"].items():
                n = str(pad["num"])
                if n and (n, local) not in pins[uid] and (n, "") not in pins[uid]:
                    issues.append(f"{ref}.{n}: no PAD_NET for footprint pad {local}")
        parts[ref] = dict(pads=actual, x=num(c["x"]), y=num(c["y"]), layer=c["layerId"],
                          angle=num(c["angle"]), footprint=meta(fp).get("title"),
                          mpn=props.get("Manufacturer Part"), value=props.get("Value"),
                          supplier=props.get("Supplier Part"), name=meta(dev).get("title"))
    lines = [[l["netName"], l["layerId"], l["width"], l["startX"], l["startY"],
              l["endX"], l["endY"]] for l in b["LINE"].values()
             if l["layerId"] in (1, 2) or 15 <= l["layerId"] <= 46]
    vias = [[v["netName"], v["holeDiameter"], v["viaDiameter"]] for v in b["VIA"].values()]
    if any(a.get("netName") for k in ("POLY", "ARC") for a in b[k].values()):
        issues.append("non-LINE routes excluded from track statistics")
    if any(a.get("netName") for a in b["PAD"].values()):
        issues.append("standalone connected pads excluded from component net comparison")
    return dict(schema="pcb-review/1", source="saved", uuid=b["header"]["uuid"],
                editor=b["header"].get("editVersion"), sha256=hashlib.sha256(raw).hexdigest(),
                title=b["META"].get("META", {}).get("title"), extent_mm=bounds(b),
                pours=len(b["POUR"]), parts=parts, lines=lines, vias=vias, issues=issues)
