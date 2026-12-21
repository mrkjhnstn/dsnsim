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


# ---------------------------------------------------------------- Mars rover
def rover() -> str:
    d = Drawing()
    gy = 162
    # distant hills, hatched on their shaded slopes
    hills_l = "M 0 126 Q 16 112 30 118 Q 40 122 46 116"
    hills_r = "M 150 116 Q 166 100 182 110 Q 192 116 200 112"
    d.hatch(f'<path d="{hills_l} L 46 134 L 0 134 Z"/>', angle=-20, spacing=2.8, w=0.4)
    d.hatch(f'<path d="{hills_r} L 200 128 L 150 128 Z"/>', angle=-20, spacing=2.8, w=0.4)
    d.path(hills_l, 0.8)
    d.path(hills_r, 0.8)
    d.path("M 0 140 L 34 138 M 160 136 L 200 135", 0.5)
    # ground and foreground texture
    d.path(f"M 0 {gy} L 200 {gy}", 1.0)
    d.hatch(f'<rect x="0" y="{gy}" width="200" height="40"/>', angle=-12, spacing=3.2, w=0.4)
    for rx_, ry_, s in [(16, gy + 12, 7), (172, gy + 18, 9), (120, gy + 26, 6), (60, gy + 24, 5)]:
        rock = [(rx_ - s, ry_ + 2), (rx_ - s * .6, ry_ - s * .7), (rx_ + s * .3, ry_ - s * .9), (rx_ + s, ry_ - s * .2), (rx_ + s * .8, ry_ + 3)]
        d.add(f'<path d="{pts_d(rock)}" fill="#05080f" stroke-width="0.9"/>')
        d.hatch(pts_d(rock), angle=50, spacing=1.6, w=0.35)
    # wheels with treads and hubs
    wheels = [(54, 150), (95, 150), (138, 150)]
    for wx, wy in wheels:
        d.circle(wx, wy, 11.5, 1.2)
        d.circle(wx, wy, 8.5, 0.5)
        d.circle(wx, wy, 2.8, 0.8)
        for k in range(16):
            a = math.radians(k * 22.5)
            d.path(f"M {wx + 8.5 * math.cos(a):.1f} {wy + 8.5 * math.sin(a):.1f} L {wx + 11.5 * math.cos(a):.1f} {wy + 11.5 * math.sin(a):.1f}", 0.5)
        for k in range(6):
            a = math.radians(k * 60 + 15)
            d.path(f"M {wx + 2.8 * math.cos(a):.1f} {wy + 2.8 * math.sin(a):.1f} L {wx + 8.5 * math.cos(a):.1f} {wy + 8.5 * math.sin(a):.1f}", 0.45)
    # rocker-bogie suspension
    d.path("M 54 150 L 74 131 L 95 150 M 74 131 L 102 124 L 118 127 L 138 150", 1.1)
    d.circle(74, 131, 2.2, 0.8)
    d.circle(110, 125, 2.2, 0.8)
    # body (warm electronics box) with deck
    body = [(46, 102), (150, 102), (154, 123), (44, 123)]
    d.hatch(pts_d(body), angle=0, spacing=2.4, w=0.45)
    d.poly(body, 1.2)
    d.poly([(40, 97), (158, 97), (158, 102), (40, 102)], 0.9)
    # MMRTG at the rear, with fins
    rt = rot([(20, 84), (46, 84), (46, 98), (20, 98)], -28, 34, 91)
    d.hatch(pts_d(rt), angle=62, spacing=1.8, w=0.4)
    d.poly(rt, 1.0)
    for t in range(5):
        x, y = rot([(23 + t * 5.5, 84)], -28, 34, 91)[0]
        x2, y2 = rot([(23 + t * 5.5, 79)], -28, 34, 91)[0]
        d.path(f"M {x:.1f} {y:.1f} L {x2:.1f} {y2:.1f}", 0.6)
    # high-gain antenna disc and UHF mast on the deck
    d.ellipse(84, 88, 12, 4.2, 1.0)
    d.path("M 84 92 L 84 97", 0.8)
    d.path("M 62 97 L 62 82 M 59 82 L 65 82", 0.8)
    # remote-sensing mast and head
    d.path("M 138 97 L 138 52 M 141 97 L 141 52", 1.0)
    d.path("M 136 74 L 143 74", 0.6)
    head = [(126, 38), (156, 38), (156, 52), (126, 52)]
    d.hatch(pts_d(head), angle=0, spacing=2.0, w=0.4)
    d.poly(head, 1.1)
    for x in (147, 153):
        d.circle(x, 45, 2.6, 0.8)
    d.poly([(130, 31), (146, 31), (146, 38), (130, 38)], 0.9)
    # robotic arm, stowed at the front, with turret
    d.path("M 152 114 L 170 124 L 176 140", 1.2)
    d.circle(170, 124, 2.2, 0.8)
    tur = [(170, 140), (184, 140), (184, 152), (170, 152)]
    d.hatch(pts_d(tur), angle=45, spacing=1.8, w=0.4)
    d.poly(tur, 1.0)
    d.path("M 177 152 L 177 158", 0.8)
    # Phobos and a few stars in the dusk sky
    d.ellipse(30, 30, 6.5, 4.5, 0.9, rot=-20)
    d.hatch('<ellipse cx="32" cy="31" rx="5" ry="3.6" transform="rotate(-20 32 31)"/>', angle=30, spacing=1.5, w=0.35)
    for x, y, s in [(92, 18, 2.8), (178, 26, 3.2), (60, 56, 2.2)]:
        d.star(x, y, s)
    d.dots([(14, 70), (118, 12), (190, 60), (76, 34)])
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
