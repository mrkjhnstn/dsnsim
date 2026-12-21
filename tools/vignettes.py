"""Generate the engraved-style corner vignettes for the sky view (site/img/vignettes/*.svg).

Line art in the manner of early-16th-century star-chart engravings: outlines plus
parallel hatching (clipped to each shaded region). Run:  python tools/vignettes.py
"""
from __future__ import annotations

import math
from pathlib import Path

INK = "#e3d3ab"
OUT = Path(__file__).resolve().parent.parent / "site" / "img" / "vignettes"


class Drawing:
    def __init__(self) -> None:
        self.defs: list[str] = []
        self.body: list[str] = []
        self.n = 0

    # --- primitives -------------------------------------------------------
    def add(self, el: str) -> None:
        self.body.append(el)

    def path(self, d: str, w: float = 1.1, fill: str = "none", extra: str = "") -> None:
        self.add(f'<path d="{d}" stroke-width="{w}" fill="{fill}" {extra}/>')

    def poly(self, pts, w: float = 1.1, close: bool = True) -> None:
        d = "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts) + (" Z" if close else "")
        self.path(d, w)

    def ellipse(self, cx, cy, rx, ry, w=1.1, rot=0.0) -> None:
        self.add(f'<ellipse cx="{cx:.1f}" cy="{cy:.1f}" rx="{rx:.1f}" ry="{ry:.1f}" transform="rotate({rot:.1f} {cx:.1f} {cy:.1f})" stroke-width="{w}" fill="none"/>')

    def circle(self, cx, cy, r, w=1.1) -> None:
        self.add(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{r:.1f}" stroke-width="{w}" fill="none"/>')

    def star(self, x, y, s=3.0) -> None:
        self.path(f"M {x - s} {y} L {x + s} {y} M {x} {y - s} L {x} {y + s}", 0.6)
        self.path(f"M {x - s * .45} {y - s * .45} L {x + s * .45} {y + s * .45} M {x - s * .45} {y + s * .45} L {x + s * .45} {y - s * .45}", 0.35)

    def dots(self, pts, r=0.55) -> None:
        for x, y in pts:
            self.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{INK}" stroke="none"/>')

    # --- hatching: parallel lines clipped to a region --------------------
    def hatch(self, clip: str, angle: float = 45, spacing: float = 3.0, w: float = 0.5, cross: float | None = None) -> None:
        if clip.lstrip().startswith("M "):   # a bare path outline
            clip = f'<path d="{clip}"/>'
        self.n += 1
        cid = f"c{self.n}"
        self.defs.append(f'<clipPath id="{cid}">{clip}</clipPath>')
        lines = []
        for ang in [angle] + ([cross] if cross is not None else []):
            a = math.radians(ang)
            dx, dy = math.cos(a), math.sin(a)
            nx, ny = -dy, dx
            k = -300.0
            while k <= 300:
                cx, cy = 100 + nx * k, 100 + ny * k
                lines.append(f"M {cx - dx * 300:.1f} {cy - dy * 300:.1f} L {cx + dx * 300:.1f} {cy + dy * 300:.1f}")
                k += spacing
        self.add(f'<path clip-path="url(#{cid})" d="{" ".join(lines)}" stroke-width="{w}" fill="none"/>')

    def svg(self) -> str:
        return (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 200 200" width="200" height="200">'
            f'<defs>{"".join(self.defs)}</defs>'
            f'<g stroke="{INK}" stroke-linecap="round" stroke-linejoin="round">{"".join(self.body)}</g></svg>'
        )


def pts_d(pts) -> str:
    return "M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts) + " Z"


def rot(pts, ang, ox, oy):
    a = math.radians(ang)
    c, s = math.cos(a), math.sin(a)
    return [(ox + (x - ox) * c - (y - oy) * s, oy + (x - ox) * s + (y - oy) * c) for x, y in pts]


def ell_pts(cx, cy, rx, ry, n=48, a0=0.0, a1=360.0):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# ---------------------------------------------------------------- Voyager
def voyager() -> str:
    d = Drawing()
    # high-gain dish, seen from slightly below; hatched in its lower half
    cx, cy, rx, ry = 96, 66, 58, 20
    d.hatch(f'<ellipse cx="{cx}" cy="{cy + 7}" rx="{rx}" ry="{ry * .82}"/>', angle=-8, spacing=2.6, w=0.45)
    d.ellipse(cx, cy, rx, ry, 1.3)
    d.ellipse(cx, cy + 3, rx * .72, ry * .7, 0.6)
    d.ellipse(cx, cy + 5, rx * .42, ry * .42, 0.6)
    for k in range(12):   # radial ribs
        a = math.radians(k * 30)
        d.path(f"M {cx + rx * .42 * math.cos(a):.1f} {cy + 5 + ry * .42 * math.sin(a):.1f} L {cx + rx * math.cos(a):.1f} {cy + ry * math.sin(a):.1f}", 0.35)
    # subreflector and struts
    d.ellipse(cx, 36, 8, 2.6, 1.0)
    for px, py in [(cx - rx * .8, cy + ry * .55), (cx + rx * .8, cy + ry * .55), (cx, cy - ry * .2)]:
        d.path(f"M {px:.1f} {py:.1f} L {cx} 38", 0.7)
    # decagonal bus under the dish
    top = [(cx + 20 * math.cos(math.radians(a)), 94 + 6.5 * math.sin(math.radians(a))) for a in range(0, 360, 36)]
    bot = [(x, y + 15) for x, y in top]
    side = [p for p in top if p[1] >= 94 - 0.5]
    d.hatch(pts_d([(cx - 20, 94), (cx + 20, 94), (cx + 20, 109), (cx - 20, 109)]), angle=90, spacing=2.2, w=0.45)
    d.poly(top, 0.9)
    d.poly(bot[0:6], 0.9, close=False)
    for x, y in side:
        d.path(f"M {x:.1f} {y:.1f} L {x:.1f} {y + 15:.1f}", 0.6)
    # science boom (truss) to the right, scan platform with cameras
    a0, b0, a1, b1 = (114, 99), (114, 105), (166, 118), (166, 124)
    d.path(f"M {a0[0]} {a0[1]} L {a1[0]} {a1[1]} M {b0[0]} {b0[1]} L {b1[0]} {b1[1]}", 0.8)
    zz = " ".join(f"L {a0[0] + (a1[0] - a0[0]) * t / 8:.1f} {(a0[1] + (a1[1] - a0[1]) * t / 8) + (6 if t % 2 else 0):.1f}" for t in range(1, 9))
    d.path(f"M {a0[0]} {a0[1]} {zz}", 0.45)
    plat = [(164, 111), (184, 107), (188, 125), (168, 129)]
    d.hatch(pts_d(plat), angle=60, spacing=2.4, w=0.45)
    d.poly(plat, 1.0)
    for y0 in (127, 133):
        d.poly([(174, y0), (186, y0 - 2), (189, y0 + 4), (177, y0 + 6)], 0.8)
    # RTG boom (truss) to the lower left, three finned generators
    a0, b0, a1, b1 = (80, 104), (84, 109), (34, 140), (38, 145)
    d.path(f"M {a0[0]} {a0[1]} L {a1[0]} {a1[1]} M {b0[0]} {b0[1]} L {b1[0]} {b1[1]}", 0.8)
    zz = " ".join(f"L {a0[0] + (a1[0] - a0[0]) * t / 7 + (4 if t % 2 else 0):.1f} {a0[1] + (a1[1] - a0[1]) * t / 7 + (5 if t % 2 else 0):.1f}" for t in range(1, 8))
    d.path(f"M {a0[0]} {a0[1]} {zz}", 0.45)
    for i in range(3):
        x0, y0 = 36 - i * 9, 141 + i * 6
        cyl = rot([(x0 - 4, y0 - 4), (x0 + 4, y0 - 4), (x0 + 4, y0 + 5), (x0 - 4, y0 + 5)], -32, x0, y0)
        d.hatch(pts_d(cyl), angle=-30, spacing=1.8, w=0.4)
        d.poly(cyl, 0.9)
        for t in (-1, 1):
            fx, fy = rot([(x0 + 7 * t, y0)], -32, x0, y0)[0]
            d.path(f"M {x0:.1f} {y0:.1f} L {fx:.1f} {fy:.1f}", 0.5)
    # magnetometer boom: long, thin, running out of frame
    d.path("M 108 110 L 200 192", 0.6)
    for t in range(1, 8):
        x, y = 108 + 92 * t / 8, 110 + 82 * t / 8
        d.path(f"M {x - 1.6:.1f} {y + 1.8:.1f} L {x + 1.6:.1f} {y - 1.8:.1f}", 0.5)
    # stars and stipple
    for x, y, s in [(18, 22, 4), (176, 30, 3.2), (150, 168, 2.6), (22, 92, 2.4), (60, 178, 3.0)]:
        d.star(x, y, s)
    d.dots([(40, 40), (132, 14), (186, 72), (12, 150), (110, 160), (90, 186), (170, 92), (52, 120), (124, 182)])
    return d.svg()


# ---------------------------------------------------------------- Juno at Jupiter
def juno() -> str:
    d = Drawing()
    jx, jy, jr = 156, 58, 104
    disk = f'<circle cx="{jx}" cy="{jy}" r="{jr}"/>'
    # banded atmosphere: belts as hatched strips clipped to the disk
    for (y0, y1, ang, sp) in [(20, 34, 2, 2.4), (52, 66, -3, 2.0), (84, 96, 3, 2.6), (116, 124, -2, 2.8), (-10, 4, 0, 2.8)]:
        d.hatch(f'<rect clip-path="url(#disk)" x="0" y="{y0}" width="200" height="{y1 - y0}"/>', angle=ang, spacing=sp, w=0.45)
    d.defs.append(f'<clipPath id="disk">{disk}</clipPath>')
    # limb darkening on the left edge (cross-hatched crescent)
    d.hatch(f'<path d="M {jx} {jy - jr} A {jr} {jr} 0 0 0 {jx} {jy + jr} A {jr * .78} {jr} 0 0 1 {jx} {jy - jr} Z"/>', angle=60, spacing=2.6, w=0.4, cross=-30)
    d.circle(jx, jy, jr, 1.3)
    for y, bend in [(20, 4), (34, 5), (52, 5), (66, 6), (84, 5), (96, 5), (116, 4), (124, 4)]:
        half = math.sqrt(max(jr ** 2 - (y - jy) ** 2, 0))
        d.path(f"M {jx - half:.1f} {y} Q {jx:.1f} {y + bend} {jx + half:.1f} {y}", 0.55, extra='clip-path="url(#disk)"')
    # Great Red Spot
    d.ellipse(118, 91, 13, 6, 1.0, rot=-4)
    d.ellipse(118, 91, 8, 3.5, 0.5, rot=-4)
    d.hatch('<ellipse cx="118" cy="91" rx="12" ry="5.5"/>', angle=20, spacing=1.6, w=0.35)
    # Juno: hexagonal body, three foreshortened solar-array wings
    bx, by = 62, 138
    flat, tilt = 0.42, -14
    hexa = [(bx + 11 * math.cos(math.radians(a)), by + 11 * flat * math.sin(math.radians(a))) for a in range(0, 360, 60)]
    hexa = rot(hexa, tilt, bx, by)
    low = [(x, y + 10) for x, y in hexa]
    d.hatch(pts_d([hexa[0], hexa[1], hexa[2], hexa[3], low[3], low[2], low[1], low[0]]), angle=90, spacing=2.0, w=0.45)
    d.poly(hexa, 1.0)
    d.poly([hexa[0], low[0], low[1], low[2], low[3], hexa[3]], 1.0, close=False)
    d.ellipse(bx, by - 6, 8, 3, 0.9, rot=tilt)   # high-gain antenna on top
    d.path(f"M {bx} {by - 3} L {bx} {by - 6}", 0.6)
    for k, th in enumerate((205, 325, 85)):
        u = (math.cos(math.radians(th)), math.sin(math.radians(th)) * flat)
        p = (-math.sin(math.radians(th)), math.cos(math.radians(th)) * flat)
        ln, wd = (64 if k != 2 else 52), 7.5
        segs = 4
        quads = []
        for s in range(segs):
            r0, r1 = 13 + ln * s / segs, 13 + ln * (s + 1) / segs - 1.2
            q = [(bx + u[0] * r0 + p[0] * wd, by + 4 + u[1] * r0 + p[1] * wd), (bx + u[0] * r1 + p[0] * wd, by + 4 + u[1] * r1 + p[1] * wd),
                 (bx + u[0] * r1 - p[0] * wd, by + 4 + u[1] * r1 - p[1] * wd), (bx + u[0] * r0 - p[0] * wd, by + 4 + u[1] * r0 - p[1] * wd)]
            q = rot(q, tilt, bx, by)
            quads.append(q)
            d.hatch(pts_d(q), angle=th * 0.5 + 40, spacing=2.2, w=0.35)
            d.poly(q, 0.9)
            m0 = ((q[0][0] + q[3][0]) / 2, (q[0][1] + q[3][1]) / 2)
            m1 = ((q[1][0] + q[2][0]) / 2, (q[1][1] + q[2][1]) / 2)
            d.path(f"M {m0[0]:.1f} {m0[1]:.1f} L {m1[0]:.1f} {m1[1]:.1f}", 0.4)
        if k == 2:   # magnetometer boom at the tip of the short wing
            tip = quads[-1]
            mx, my = (tip[1][0] + tip[2][0]) / 2, (tip[1][1] + tip[2][1]) / 2
            ex, ey = mx + u[0] * 10, my + u[1] * 10
            d.path(f"M {mx:.1f} {my:.1f} L {ex:.1f} {ey:.1f}", 0.7)
            d.poly(rot([(ex - 3, ey - 2), (ex + 3, ey - 2), (ex + 3, ey + 2), (ex - 3, ey + 2)], tilt, ex, ey), 0.8)
    for x, y, s in [(22, 30, 3.4), (40, 92, 2.4), (14, 176, 3.0), (110, 186, 2.6)]:
        d.star(x, y, s)
    d.dots([(12, 60), (34, 120), (58, 18), (80, 70), (100, 172), (130, 160), (150, 188), (30, 150)])
    return d.svg()


# ---------------------------------------------------------------- Mars rover (Perseverance, 3/4 front view)
BG = "#05080f"   # background fill, so nearer parts hide what is behind them


def rover() -> str:
    d = Drawing()
    # Oblique view: x to the right, y up, z (depth, toward the back) goes up-left on screen.
    OX, OY, DX, DY = 104, 168, -0.55, -0.28

    def P(x, y, z):
        return (OX + x + z * DX, OY - y + z * DY)

    def face(pts3, hatch=None, w=1.1):
        pts = [P(*q) for q in pts3]
        d.add(f'<path d="{pts_d(pts)}" fill="{BG}" stroke-width="{w}"/>')
        if hatch:
            d.hatch(pts_d(pts), **hatch)
            d.add(f'<path d="{pts_d(pts)}" fill="none" stroke-width="{w}"/>')

    def box(x0, x1, y0, y1, z0, z1, front=None, top=None, left=None, w=1.0):
        """Visible faces from this viewpoint: left (x0), top (y1), front (z0)."""
        face([(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], left, w)
        face([(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], top, w)
        face([(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0)], front, w)

    def disc(x, yc, zc, r, n=40):
        return [P(x, yc + r * math.sin(2 * math.pi * k / n), zc + r * math.cos(2 * math.pi * k / n)) for k in range(n)]

    def wheel(xo, xi, zc, r=14.0):
        """Cylinder wheel: tread between two discs, outer face with hub and curved spokes."""
        outer, inner = disc(xo, r, zc, r), disc(xi, r, zc, r)
        n = len(outer)
        # silhouette: the two discs joined by their outermost tangents
        d.add(f'<path d="{pts_d(inner)}" fill="{BG}" stroke-width="0.9"/>')
        hull = outer[n // 4: 3 * n // 4 + 1] + inner[3 * n // 4:] + inner[: n // 4 + 1]
        d.add(f'<path d="{pts_d(hull)}" fill="{BG}" stroke-width="0"/>')
        for k in range(0, n, 2):   # cleats across the tread
            (a, b), (c, e) = outer[k], inner[k]
            d.path(f"M {a:.1f} {b:.1f} L {c:.1f} {e:.1f}", 0.45)
        d.path(f"M {outer[n // 4][0]:.1f} {outer[n // 4][1]:.1f} L {inner[n // 4][0]:.1f} {inner[n // 4][1]:.1f} M {outer[3 * n // 4][0]:.1f} {outer[3 * n // 4][1]:.1f} L {inner[3 * n // 4][0]:.1f} {inner[3 * n // 4][1]:.1f}", 0.9)
        d.add(f'<path d="{pts_d(outer)}" fill="{BG}" stroke-width="1.2"/>')
        d.hatch(pts_d(disc(xo, r, zc, r * 0.98)), angle=72, spacing=2.6, w=0.35)
        d.add(f'<path d="{pts_d(disc(xo, r, zc, r * 0.82))}" fill="none" stroke-width="0.5"/>')
        hub = disc(xo, r, zc, 2.6, 16)
        d.add(f'<path d="{pts_d(hub)}" fill="{BG}" stroke-width="0.8"/>')
        for k in range(6):   # curved spokes
            a0 = 2 * math.pi * k / 6
            pts = [P(xo, r + rr * math.sin(a0 + rr / r * 0.9), zc + rr * math.cos(a0 + rr / r * 0.9)) for rr in (2.6, 5.5, 8.5, 9.8)]
            d.path("M " + " L ".join(f"{x:.1f} {y:.1f}" for x, y in pts), 0.6)

    def bar(a3, b3, wpx=5.0, hatch_ang=30):
        """Arm or leg link drawn as a flat bar between two 3-D points."""
        (x1, y1), (x2, y2) = P(*a3), P(*b3)
        L = math.hypot(x2 - x1, y2 - y1) or 1
        nx, ny = -(y2 - y1) / L * wpx / 2, (x2 - x1) / L * wpx / 2
        pts = [(x1 + nx, y1 + ny), (x2 + nx, y2 + ny), (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)]
        d.add(f'<path d="{pts_d(pts)}" fill="{BG}" stroke-width="1.0"/>')
        d.hatch(pts_d(pts), angle=hatch_ang, spacing=1.8, w=0.35)

    def joint(p3, r=3.2):
        x, y = P(*p3)
        d.add(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r}" fill="{BG}" stroke-width="0.9"/>')
        d.circle(x, y, r * 0.45, 0.5)

    # --- landscape: hills on the horizon, ground hatching that widens toward the viewer
    hz = 96
    hills = f"M 0 {hz + 2} Q 22 {hz - 10} 44 {hz - 4} Q 60 {hz} 74 {hz - 6} Q 104 {hz - 18} 132 {hz - 6} Q 160 {hz + 4} 200 {hz - 8}"
    d.hatch(f'<path d="{hills} L 200 {hz + 6} L 0 {hz + 6} Z"/>', angle=-18, spacing=2.6, w=0.4)
    d.path(hills, 0.8)
    y, k = hz + 6, 0
    while y < 200:
        d.path(f"M 0 {y:.1f} L 200 {y - 3:.1f}", 0.3)
        k += 1
        y += 1.2 + k * 0.42
    # shadow under and behind the rover (cross-hatched)
    sh = [P(-34, 0, 64), P(46, 0, 64), P(62, 0, -4), P(-20, 0, -4)]
    d.add(f'<path d="{pts_d(sh)}" fill="{BG}" stroke-width="0"/>')
    d.hatch(pts_d(sh), angle=8, spacing=1.6, w=0.4, cross=-60)

    # --- rear and right-hand wheels (farthest first)
    wheel(31, 40, 54)
    wheel(-31, -40, 54)
    wheel(31, 40, 30)
    wheel(-31, -40, 30)
    # rocker-bogie on the left side
    bar((-37, 14, 54), (-37, 28, 42))
    bar((-37, 14, 30), (-37, 28, 42))
    bar((-37, 28, 42), (-35, 36, 20), 5.5)
    joint((-37, 28, 42))

    # --- body (warm electronics box) and deck equipment
    box(-28, 28, 28, 50, 0, 60,
        front=dict(angle=0, spacing=2.8, w=0.35),
        left=dict(angle=-26, spacing=1.7, w=0.45),
        top=None)
    for xx in (-8, 8):   # front-face details: panels and rivet rows
        a, b = P(xx, 30, 0), P(xx, 48, 0)
        d.path(f"M {a[0]:.1f} {a[1]:.1f} L {b[0]:.1f} {b[1]:.1f}", 0.5)
    box(-18, 6, 50, 56, 8, 30, front=dict(angle=90, spacing=2.0, w=0.35), left=dict(angle=-30, spacing=1.6, w=0.35))
    box(8, 24, 50, 58, 14, 40, front=dict(angle=0, spacing=2.0, w=0.35), left=dict(angle=-30, spacing=1.6, w=0.35))
    hga = [P(0 + 7 * math.cos(t / 20 * 2 * math.pi), 60, 44 + 7 * math.sin(t / 20 * 2 * math.pi)) for t in range(20)]   # high-gain antenna disc
    d.add(f'<path d="{pts_d(hga)}" fill="{BG}" stroke-width="0.9"/>')
    a, b = P(0, 56, 44), P(0, 60, 44)
    d.path(f"M {a[0]:.1f} {a[1]:.1f} L {b[0]:.1f} {b[1]:.1f}", 0.8)
    # MMRTG at the back, angled up
    box(-10, 10, 42, 58, 60, 72, front=dict(angle=80, spacing=1.6, w=0.35), left=dict(angle=-60, spacing=1.6, w=0.35), top=dict(angle=10, spacing=2.2, w=0.3))

    # --- remote-sensing mast and head (SuperCam with its big lens, Mastcam-Z below)
    bar((-20, 50, 6), (-20, 100, 6), 5.0, hatch_ang=90)
    joint((-20, 78, 6), 2.6)
    box(-26, -14, 88, 94, 2, 8, front=dict(angle=0, spacing=1.5, w=0.35), left=dict(angle=-30, spacing=1.5, w=0.35))
    box(-32, -4, 100, 118, -2, 12, front=dict(angle=0, spacing=2.6, w=0.3), left=dict(angle=-28, spacing=1.6, w=0.45))
    lx, ly = P(-12, 109, -2)
    d.add(f'<ellipse cx="{lx:.1f}" cy="{ly:.1f}" rx="5.6" ry="5.8" fill="{BG}" stroke-width="1.1"/>')
    d.ellipse(lx, ly, 3.6, 3.8, 0.7)
    d.hatch(f'<ellipse cx="{lx:.1f}" cy="{ly:.1f}" rx="3.4" ry="3.6"/>', angle=45, spacing=1.2, w=0.3, cross=-45)
    box(-34, -6, 94, 100, -1, 7, front=dict(angle=0, spacing=1.5, w=0.3))
    for xx in (-29, -11):
        cx_, cy_ = P(xx, 97, -1)
        d.circle(cx_, cy_, 1.8, 0.7)

    # --- front wheels and the near rocker leg
    wheel(31, 40, 6)
    bar((-35, 36, 20), (-37, 32, 6), 5.5)
    box(-41, -33, 28, 36, 2, 10, front=dict(angle=90, spacing=1.4, w=0.35), left=dict(angle=-30, spacing=1.4, w=0.35))   # steering actuator
    wheel(-31, -40, 6)

    # --- robotic arm, raised, with the turret (drill, instruments)
    sh3, el3, wr3 = (22, 36, 0), (44, 10, -18), (48, 70, -18)
    bar(sh3, el3, 6.0, hatch_ang=-40)
    joint(sh3, 3.6)
    bar(el3, wr3, 6.5, hatch_ang=80)
    joint(el3, 4.2)
    joint(wr3, 4.0)
    box(36, 62, 70, 92, -30, -12, front=dict(angle=0, spacing=1.8, w=0.35), left=dict(angle=-30, spacing=1.5, w=0.45), top=dict(angle=60, spacing=2.4, w=0.3))
    dx_, dy_ = P(52, 81, -30)   # drill bit housing, pointing at the viewer
    d.add(f'<circle cx="{dx_:.1f}" cy="{dy_:.1f}" r="5" fill="{BG}" stroke-width="1.0"/>')
    d.circle(dx_, dy_, 2.2, 0.7)
    ix, iy = P(36, 82, -22)    # round instrument face on the turret's side
    d.add(f'<ellipse cx="{ix:.1f}" cy="{iy:.1f}" rx="3.2" ry="5" fill="{BG}" stroke-width="0.9"/>')
    box(62, 70, 76, 86, -26, -18, front=dict(angle=90, spacing=1.4, w=0.3))   # drill motor

    # --- foreground rocks
    for rx_, ry_, s_ in [(22, 178, 8), (178, 186, 10), (150, 172, 5), (60, 192, 6)]:
        rock = [(rx_ - s_, ry_ + 2), (rx_ - s_ * .6, ry_ - s_ * .6), (rx_ + s_ * .4, ry_ - s_ * .8), (rx_ + s_, ry_ - s_ * .1), (rx_ + s_ * .7, ry_ + 3)]
        d.add(f'<path d="{pts_d(rock)}" fill="{BG}" stroke-width="0.9"/>')
        d.hatch(pts_d(rock), angle=50, spacing=1.5, w=0.35)
    # a few stars in the evening sky
    for x, y_, s_ in [(14, 20, 3.2), (176, 18, 2.8), (130, 40, 2.2)]:
        d.star(x, y_, s_)
    d.dots([(40, 12), (96, 22), (188, 56), (8, 66), (150, 8)])
    return d.svg()


# ---------------------------------------------------------------- Artemis II at the Moon
def artemis() -> str:
    d = Drawing()
    mx, my, mr = 190, 250, 150
    moon = f'<circle cx="{mx}" cy="{my}" r="{mr}"/>'
    d.defs.append(f'<clipPath id="moon">{moon}</clipPath>')
    # night side: cross-hatched crescent along the left limb
    d.hatch(f'<path d="M {mx} {my - mr} A {mr} {mr} 0 0 0 {mx - mr} {my} L {mx - mr} {my + mr} L {mx - mr * .66} {my + mr} A {mr * .8} {mr} 0 0 1 {mx} {my - mr} Z"/>', angle=35, spacing=2.6, w=0.4, cross=-45)
    # maria: lightly hatched patches
    for (cx, cy, rx, ry, a) in [(142, 162, 22, 10, -15), (184, 140, 16, 7, 10), (112, 196, 14, 6, -5)]:
        d.hatch(f'<ellipse clip-path="url(#moon)" cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" transform="rotate({a} {cx} {cy})"/>', angle=10, spacing=2.4, w=0.35)
    d.circle(mx, my, mr, 1.3)
    # craters: rim plus shaded inner wall
    for (cx, cy, r) in [(160, 118, 9), (126, 144, 7), (180, 172, 11), (148, 192, 6), (192, 112, 5), (106, 172, 5), (168, 148, 4)]:
        d.ellipse(cx, cy, r, r * .42, 1.0)
        d.hatch(f'<path d="M {cx - r} {cy} A {r} {r * .42} 0 0 1 {cx + r} {cy} A {r * .8} {r * .28} 0 0 0 {cx - r} {cy} Z"/>', angle=20, spacing=1.4, w=0.35)
    # Orion: crew module, service module, engine, four solar-array wings in an X
    ox, oy, ang = 58, 56, -22

    def T(pts):
        return rot([(ox + x, oy + y) for x, y in pts], ang, ox, oy)

    cm = T([(-30, -6), (0, -14), (0, 14), (-30, 6)])
    d.hatch(pts_d(T([(-30, 0), (0, 0), (0, 14), (-30, 6)])), angle=ang + 70, spacing=1.8, w=0.4)
    d.poly(cm, 1.2)
    d.poly(T([(-36, -3.5), (-30, -3.5), (-30, 3.5), (-36, 3.5)]), 0.9)   # docking adapter
    d.poly(T([(-20, -6.5), (-15, -7.5), (-15, -3.5), (-20, -2.8)]), 0.7)  # window
    d.poly(T([(0, -14), (3, -14), (3, 14), (0, 14)]), 0.9)                # heat-shield band
    sm = T([(3, -12), (34, -12), (34, 12), (3, 12)])
    d.hatch(pts_d(sm), angle=ang + 90, spacing=2.2, w=0.45)
    d.poly(sm, 1.2)
    for x in (11, 19, 27):
        a0, a1 = T([(x, -12), (x, 12)])
        d.path(f"M {a0[0]:.1f} {a0[1]:.1f} L {a1[0]:.1f} {a1[1]:.1f}", 0.4)
    d.poly(T([(34, -5), (47, -10), (47, 10), (34, 5)]), 1.0)              # engine bell
    for t in (0.3, 0.6):
        a0, a1 = T([(34 + 13 * t, -5 - 5 * t), (34 + 13 * t, 5 + 5 * t)])
        d.path(f"M {a0[0]:.1f} {a0[1]:.1f} L {a1[0]:.1f} {a1[1]:.1f}", 0.4)
    for wa in (52, 128, 232, 308):
        u = (math.cos(math.radians(wa)), math.sin(math.radians(wa)) * 0.55)
        p = (-u[1], u[0])
        root = (20, 0)
        for s in range(3):
            r0, r1 = 13 + s * 15, 13 + (s + 1) * 15 - 1.5
            q = [(root[0] + u[0] * r0 + p[0] * 5, root[1] + u[1] * r0 + p[1] * 5), (root[0] + u[0] * r1 + p[0] * 5, root[1] + u[1] * r1 + p[1] * 5),
                 (root[0] + u[0] * r1 - p[0] * 5, root[1] + u[1] * r1 - p[1] * 5), (root[0] + u[0] * r0 - p[0] * 5, root[1] + u[1] * r0 - p[1] * 5)]
            q = T(q)
            d.hatch(pts_d(q), angle=wa + 45, spacing=2.0, w=0.35)
            d.poly(q, 0.9)
        a0, a1 = T([(root[0] + u[0] * 4, root[1] + u[1] * 4), (root[0] + u[0] * 13, root[1] + u[1] * 13)])
        d.path(f"M {a0[0]:.1f} {a0[1]:.1f} L {a1[0]:.1f} {a1[1]:.1f}", 0.7)
    # crescent Earth, high in the sky
    ex, ey, er = 168, 30, 12
    d.hatch(f'<path d="M {ex} {ey - er} A {er} {er} 0 0 0 {ex} {ey + er} A {er * .45} {er} 0 0 0 {ex} {ey - er} Z"/>', angle=40, spacing=1.6, w=0.35, cross=-50)
    d.circle(ex, ey, er, 1.0)
    d.path(f"M {ex} {ey - er} A {er * .45} {er} 0 0 0 {ex} {ey + er}", 0.6)
    for x, y, s in [(20, 22, 3.4), (120, 20, 2.6), (14, 128, 2.8), (196, 70, 2.4)]:
        d.star(x, y, s)
    d.dots([(46, 12), (96, 40), (140, 60), (24, 96), (10, 170), (40, 150), (190, 12)])
    return d.svg()


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, fn in [("voyager", voyager), ("juno", juno), ("rover", rover), ("artemis", artemis)]:
        (OUT / f"{name}.svg").write_text(fn())
        print("wrote", OUT / f"{name}.svg")


if __name__ == "__main__":
    main()
