"""Compare simple one-layer 45-degree paths. Read-only advisory geometry, not DRC."""
import argparse
from math import cos, sin, radians, hypot, dist, copysign
from itertools import pairwise
import json
import sys
from pathlib import Path
from epcb import MIL, decode, num, string


def cross(p, q, r):
    return (q[0]-p[0])*(r[1]-p[1]) - (q[1]-p[1])*(r[0]-p[0])


def point_dist(p, a, b):
    x, y = b[0]-a[0], b[1]-a[1]
    if x == y == 0:
        return dist(p,a)
    t = min(1, max(0, ((p[0]-a[0])*x+(p[1]-a[1])*y)/(x*x+y*y)))
    return dist(p,(a[0]+t*x,a[1]+t*y))


def segment_dist(a,b,c,d):
    if cross(a,b,c)*cross(a,b,d) < 0 and cross(c,d,a)*cross(c,d,b) < 0:
        return 0
    return min(point_dist(a,c,d), point_dist(b,c,d), point_dist(c,a,b), point_dist(d,a,b))


def hits_box(a,b,center,half_x,half_y):
    lo, hi = 0.0, 1.0
    for u,v,c,r in zip(a,b,center,(half_x,half_y)):
        if u == v:
            if abs(u-c) > r:
                return False
        else:
            p,q = sorted(((c-r-u)/(v-u),(c+r-u)/(v-u)))
            lo,hi = max(lo,p), min(hi,q)
            if lo > hi:
                return False
    return True


def paths(a,b):
    dx,dy = b[0]-a[0], b[1]-a[1]
    length = min(abs(dx),abs(dy))
    vx,vy = copysign(length,dx),copysign(length,dy)
    straight = (dx-vx,dy-vy)
    # Shift the straight part along the diagonal, then exchange their roles.
    for first,second in [((vx,vy),straight),(straight,(vx,vy))]:
        for step in range(9):
            lead = tuple(a[i]+first[i]*step/8 for i in range(2))
            tail = tuple(lead[i]+second[i] for i in range(2))
            pts = [a]
            for p in (lead,tail,b):
                if dist(p,pts[-1]) > 1e-7:
                    if len(pts)>1 and abs(cross(pts[-2],pts[-1],p)) < 1e-7:
                        pts.pop()
                    pts.append(p)
            pts[-1] = b
            yield tuple(pts)


def positive(v):
    if num(v) <= 0:
        raise ValueError("positive dimensions required")
    return v


def suggest(board, ends, layer, width, gap, box):
    m = board["map"]
    if board["schema"]!="pcb-review/1" or board["source"]!="live" or not m or not m["pads"]:
        raise ValueError("need live.js with geometry:true")
    if len(m["vias"]) != len(board["vias"]) or len(m["pads"]) < len(m["ends"]):
        raise ValueError("incomplete geometry")
    points, nets = [], set()
    for label in ends:
        matches = [item for item in m["ends"] if item[0]==label]
        if len(matches)!=1 or matches[0][2] not in (layer,12):
            raise ValueError(f"ambiguous, missing or wrong layer: {label}")
        _,n,side,x,y=matches[0]
        if not any(p[:4]==[n,side,x,y] for p in m["pads"]):
            raise ValueError(f"pad missing in geometry: {label}")
        points.append((num(x),num(y)))
        nets.add(string(n))
    if len(nets)!=1 or dist(*points)<1e-6:
        raise ValueError("need two distinct pads on the same named net")
    net=nets.pop()
    if layer not in (1,2):
        raise ValueError("outer layers only")
    margin=positive(width)/2+positive(gap)
    x0,y0,x1,y1=map(num,box)
    for x,y in points:
        if not (x0+margin <= x <= x1-margin and y0+margin <= y <= y1-margin):
            raise ValueError("endpoints outside routing box with margin")
    # These monotonic paths stay inside the rectangle spanned by the endpoints.
    rects,tracks=[],[]
    for n,l,x,y,angle,pad,hole in m["pads"]:
        if n==net or l not in (layer,12):
            continue
        if pad[0] not in ("RECT","OVAL","ELLIPSE") or (hole and hole[0]!="ROUND"):
            raise ValueError("unsupported pad or slot")
        drill=positive(hole[1]) if hole else 0
        w,h=max(positive(pad[1]),drill),max(positive(pad[2]),drill)
        c,s=abs(cos(radians(num(angle)))),abs(sin(radians(angle)))
        rects.append(((num(x),num(y)),margin+(w*c+h*s)/2,margin+(w*s+h*c)/2))
    for n,x,y,d in m["vias"]:
        if n!=net:
            tracks.append(((num(x),num(y)),(x,y),margin+positive(d)/2))
    for n,l,w,x,y,u,v in board["lines"]:
        if n!=net and l==layer:
            tracks.append(((num(x),num(y)),(num(u),num(v)),margin+positive(w)/2))
    def blocked(a,b):
        return (any(hits_box(a,b,*r) for r in rects)
                or any(segment_dist(a,b,c,d)<r-1e-7 for c,d,r in tracks))
    good=[]
    for p in sorted(set(paths(*points)),key=lambda p:(len(p),p)):
        if any(blocked(a,b) for a,b in pairwise(p)):
            continue
        spans=[dist(a,b) for a,b in pairwise(p)]
        good.append(dict(points_mil=p,length_mm=round(sum(spans)*MIL,4),min_segment_mil=round(min(spans),4)))
    good.sort(key=lambda g:(len(g["points_mil"]),-g["min_segment_mil"]))
    return dict(pcb=board["uuid"],net=net,layer=layer,width_mil=width,gap_mil=gap,
                candidates=good[:3],limits="Centerline sketches only. Ignores same-net objects, fills, arcs, edge, keepouts, actual rules and return paths. Inspect before use and rerun DRC.")


if __name__=="__main__":
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument("snapshot",type=Path)
    ap.add_argument("pins",nargs=2)
    ap.add_argument("--layer",type=int,required=True,choices=[1,2])
    ap.add_argument("--width",type=float,required=True)
    ap.add_argument("--gap",type=float,required=True)
    ap.add_argument("--box",type=float,nargs=4,required=True)
    args=ap.parse_args()
    try:
        board=decode(args.snapshot.read_text(encoding="utf-8-sig"))
        if "ok" in board:
            if board["ok"] is not True:
                raise ValueError("editor call failed")
            board=board.get("data",board.get("value"))
        result=suggest(board,args.pins,args.layer,args.width,args.gap,args.box)
        print(json.dumps(result,ensure_ascii=False,allow_nan=False,indent=2))
        sys.exit(0 if result["candidates"] else 1)
    except (KeyError,ValueError,TypeError,IndexError,AttributeError,OSError,ArithmeticError) as e:
        print(json.dumps({"result":"invalid_input","reason":str(e)},ensure_ascii=False))
        sys.exit(2)
