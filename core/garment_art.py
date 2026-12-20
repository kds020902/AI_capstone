"""사진이 없는 옷의 대체 그림: 옷 종류별 모양에 그 옷의 색을 입힌 SVG (외부 이미지·저작권 문제 없음).

스타터 옷장처럼 사진이 없는 옷이 모두 같은 회색 그림으로 보이지 않게 한다. 분류표의 42종을 모두 그리고,
모르는 종류는 대분류의 대표 모양으로 그린다. 그림은 정사각형이라 사진 카드와 높이가 같다.
"""
from __future__ import annotations

import re

from core.colors import _PALETTE, normalize_color
from core.taxonomy import canonical_subcategory

TILE = "#F0F2F6"          # 사진 카드의 바탕색(core/media.py square_jpeg)과 같음
_BASE = {"black": "#26272c", "white": "#f8f7f3", "gray": "#9a9ca3"}
SWATCH = {**_BASE, **{k: "#%02x%02x%02x" % v for k, v in _PALETTE.items()}}
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
FALLBACK = {"상의": "긴팔 티셔츠", "하의": "치노팬츠", "원피스": "원피스", "아우터": "가디건", "신발": "스니커즈"}


def fill_of(color):
    """옷 색 → 채움색. 사진으로 등록한 옷은 hex 그대로, 이름이면 기준색, 모르면 중간 회색."""
    s = str(color or "").strip()
    if _HEX.match(s):
        return s.lower()
    return SWATCH.get(normalize_color(color) or "", "#b9b6ae")


def _rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def _mix(a, b, t):
    return "#" + "".join(f"{round(min(255, max(0, x + (y - x) * t))):02x}" for x, y in zip(_rgb(a), _rgb(b)))


def _lum(h):
    r, g, b = _rgb(h)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255


def _n(v):
    return f"{v:.1f}".rstrip("0").rstrip(".")


class _Pen:
    """그리기 도구: 채운 모양, 장식 모양, 선, 밑창, 단추 등을 SVG 조각으로 쌓는다."""

    def __init__(self, fill):
        dark = _lum(fill) < 0.32
        self.fill = fill
        self.edge = _mix(fill, "#ffffff", 0.34) if dark else _mix(fill, "#1a1814", 0.42)
        self.detail = _mix(fill, "#ffffff", 0.3) if dark else _mix(fill, "#1a1814", 0.3)
        self.trim_fill = _mix(fill, "#ffffff", 0.14) if dark else _mix(fill, "#1a1814", 0.12)
        self.sole_fill = "#e9e6df" if dark else _mix(fill, "#ffffff", 0.55)
        self.parts = []
        self._line = (f'fill="none" stroke="{self.detail}" stroke-width="1.15" stroke-linecap="round" '
                      'stroke-linejoin="round"')

    def shape(self, d):
        self.parts.append(f'<path d="{d}" fill="{self.fill}" stroke="{self.edge}" stroke-width="1.6" stroke-linejoin="round"/>')

    def trim(self, d, fill=None):
        self.parts.append(f'<path d="{d}" fill="{fill or self.trim_fill}" stroke="{self.edge}" stroke-width="1.2" stroke-linejoin="round"/>')

    def sole(self, d):
        self.trim(d, self.sole_fill)

    def line(self, d, opacity=None):
        self.parts.append(f'<path d="{d}" {self._line}' + (f' opacity="{opacity}"' if opacity else "") + "/>")

    def strap(self, d):
        for color, width in ((self.edge, 7.5), (self.fill, 5)):
            self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}" stroke-linecap="round" stroke-linejoin="round"/>')

    def dot(self, x, y, r=1.45):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{self.detail}"/>')

    def ring(self, x, y, r):
        self.parts.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="none" stroke="{self.detail}" stroke-width="1.15"/>')

    def buttons(self, x, ys):
        for y in ys:
            self.dot(x, y)

    def collar(self):
        self.trim("M49 24 L45 35 L57 41 L60 38 L63 41 L75 35 L71 24 L60 38 Z")

    def hood(self):
        self.parts.append(f'<path d="M43 30 Q40 6 60 6 Q80 6 77 30 Z" fill="{self.trim_fill}" stroke="{self.edge}" stroke-width="1.5" stroke-linejoin="round"/>')

    def cuffs(self, b, h=4):
        """소매 끝단 선: 소매 방향으로 h 만큼 올려 긋는다."""
        if not b.get("cuff"):
            return
        ox, oy, ix, iy = b["cuff"]
        dx, dy = b["L"] - 1 - (ox + ix) / 2, 42 - (oy + iy) / 2
        n = (dx * dx + dy * dy) ** 0.5
        ux, uy = dx / n * h, dy / n * h
        self.line(f"M{_n(ox + ux)} {_n(oy + uy)} L{_n(ix + ux)} {_n(iy + uy)} "
                  f"M{_n(120 - ox - ux)} {_n(oy + uy)} L{_n(120 - ix - ux)} {_n(iy + uy)}")

    def knit(self, b):
        self.line(" ".join(f"M{x} 46 V{b['hem'] - 10}" for x in range(b["L"] + 6, b["R"] - 2, 6)), opacity=".55")

    def fuzz(self, b):
        d = []
        for y in range(56, b["hem"] - 6, 12):
            x = b["L"] + 6 + ((y // 12) % 2) * 5
            while x < b["R"] - 3:
                d.append(f"M{x} {y} q2 -3 4 0")
                x += 10
        self.line(" ".join(d), opacity=".5")


def _body(sleeve="long", w=25, hem=112, neck="round", vdepth=20, scoop=11, nw=11):
    """윗옷 몸판. sleeve: 'none' | 'short' | 'long'"""
    cx, ny = 60, 24
    L, R, nl, nr = cx - w, cx + w, cx - nw, cx + nw
    cuff = None
    if sleeve == "none":
        d = f"M{nl} {ny} L{L + 5} 29 Q{L + 9} 44 {L} 58 L{L} {hem} H{R} L{R} 58 Q{R - 9} 44 {R - 5} 29 L{nr} {ny}"
    else:
        long = sleeve == "long"
        ox, oy = (L - 21, min(hem - 12, 104)) if long else (L - 19, 53)
        ix, iy = (L - 9, oy + 5) if long else (L - 8, 61)
        d = (f"M{nl} {ny} L{L - 2} 30 L{ox} {oy} L{ix} {iy} L{L} 54 L{L} {hem} H{R} L{R} 54 L{120 - ix} {iy} "
             f"L{120 - ox} {oy} L{R + 2} 30 L{nr} {ny}")
        if long:
            cuff = (ox, oy, ix, iy)
    d += f" L{cx} {ny + vdepth} Z" if neck == "v" else f" Q{cx} {ny + scoop} {nl} {ny} Z"
    return {"d": d, "L": L, "R": R, "hem": hem, "nl": nl, "nr": nr, "cuff": cuff}


def _neckline(b, depth):
    return f"M{b['nl'] - 1} 25 Q60 {depth} {b['nr'] + 1} 25"


def _hem(b, y):
    return f"M{b['L']} {y} H{b['R']}"


# ---------------------------------------------------------------- 상의
def _tee(p):
    b = _body("short"); p.shape(b["d"]); p.line(_neckline(b, 39))


def _long_tee(p):
    b = _body("long"); p.shape(b["d"]); p.line(_neckline(b, 39)); p.cuffs(b)


def _sport_tee(p):
    b = _body("short", w=24); p.shape(b["d"]); p.line(_neckline(b, 39) + " M36 40 L40 108 M84 40 L80 108")


def _sleeveless(p):
    b = _body("none", w=22, scoop=18, nw=12); p.shape(b["d"]); p.line("M47 25 Q60 46 73 25")


def _shirt(p):
    b = _body("long", neck="v", vdepth=14); p.shape(b["d"]); p.collar(); p.line("M60 38 V112")
    p.buttons(60, (50, 64, 78, 92)); p.cuffs(b); p.line("M68 56 h10 v9 h-10 z")


def _blouse(p):
    b = _body("long", neck="v", vdepth=16, w=26); p.shape(b["d"])
    p.line("M49 24 Q52 34 60 40 Q68 34 71 24 M60 40 V112 M60 44 q-6 6 -4 14 M60 44 q6 6 4 14"); p.cuffs(b)


def _polo(p):
    b = _body("short", neck="v", vdepth=12); p.shape(b["d"]); p.collar(); p.line("M57 36 V56 H63 V36"); p.buttons(60, (42, 50))


def _sweatshirt(p):
    b = _body("long", w=27, hem=110); p.shape(b["d"]); p.line(_neckline(b, 40) + " M54 33 L60 41 L66 33")
    p.cuffs(b, 5); p.line(_hem(b, 104))


def _hoodie(p):
    b = _body("long", w=27, hem=110); p.hood(); p.shape(b["d"])
    p.line(_neckline(b, 42) + " M56 38 V56 M64 38 V56 M44 84 L48 74 H72 L76 84 V98 H44 Z"); p.cuffs(b, 5); p.line(_hem(b, 104))


def _knit(p):
    b = _body("long", w=26, hem=110); p.shape(b["d"]); p.line(_neckline(b, 40)); p.knit(b); p.cuffs(b, 6); p.line(_hem(b, 103))


def _turtleneck(p):
    b = _body("long", w=24, scoop=2); p.shape("M48 26 V13 Q60 9 72 13 V26 Z"); p.shape(b["d"])
    p.line("M48 19 Q60 15 72 19"); p.knit(b); p.cuffs(b, 6)


# ---------------------------------------------------------------- 겉옷
def _cardigan(p):
    b = _body("long", neck="v", vdepth=30, w=26, hem=114); p.shape(b["d"])
    p.line("M60 54 V114 M49 25 L57 54 M71 25 L63 54"); p.buttons(60, (62, 76, 90, 104)); p.cuffs(b, 6); p.line(_hem(b, 108))


def _denim_jacket(p):
    b = _body("long", neck="v", vdepth=12, w=27, hem=104); p.shape(b["d"]); p.collar()
    p.line("M60 36 V104 M38 62 h14 v10 h-14 z M68 62 h14 v10 h-14 z M38 66 h14 M68 66 h14 M45 72 V98 M75 72 V98")
    p.buttons(60, (46, 60, 74, 88)); p.cuffs(b, 5); p.line(_hem(b, 98))


def _bomber(p):
    b = _body("long", w=28, hem=104, scoop=6); p.shape(b["d"])
    p.trim(f"M{b['nl'] - 2} 23 Q60 33 {b['nr'] + 2} 23 L{b['nr']} 28 Q60 38 {b['nl']} 28 Z"); p.line("M60 33 V98")
    p.trim(f"M{b['L']} 98 H{b['R']} V104 H{b['L']} Z"); p.cuffs(b, 6); p.line("M40 74 l8 14 M80 74 l-8 14")


def _windbreaker(p):
    b = _body("long", w=27, hem=110, scoop=4); p.hood(); p.shape(b["d"])
    p.line("M60 28 V110 M48 26 L60 34 L72 26 M33 62 H87 M42 84 l7 12 M78 84 l-7 12"); p.cuffs(b, 4)


def _field_jacket(p):
    b = _body("long", neck="v", vdepth=12, w=28, hem=118); p.shape(b["d"]); p.collar()
    p.line("M60 36 V118 M36 50 h14 v12 h-14 z M70 50 h14 v12 h-14 z M36 84 h15 v16 h-15 z M69 84 h15 v16 h-15 z M32 76 H88")
    p.buttons(60, (46, 68, 108)); p.cuffs(b, 5)


def _blazer(p):
    b = _body("long", neck="v", vdepth=34, w=26, hem=116); p.shape(b["d"])
    p.trim("M49 24 L60 58 L52 50 L46 40 Z M71 24 L60 58 L68 50 L74 40 Z")
    p.line("M60 58 V116 M38 86 h12 M70 86 h12 M66 62 h9"); p.buttons(60, (70, 84)); p.cuffs(b, 3)


def _coat(p):
    b = _body("long", neck="v", vdepth=32, w=27, hem=140); p.shape(b["d"])
    p.trim("M49 24 L60 56 L51 48 L45 38 Z M71 24 L60 56 L69 48 L75 38 Z")
    p.line("M60 56 V140 M36 94 l12 3 M84 94 l-12 3"); p.buttons(54, (68, 88)); p.buttons(66, (68, 88)); p.cuffs(b, 4)


def _padding(p):
    b = _body("long", w=29, hem=114, scoop=3); p.shape("M46 26 Q46 12 60 12 Q74 12 74 26 Z"); p.shape(b["d"])
    p.line("M60 24 V114 M31 52 H89 M31 70 H89 M31 86 H89 M31 101 H89 M46 20 Q60 16 74 20")
    p.line("M24 62 l9 4 M96 62 l-9 4 M18 80 l10 4 M102 80 l-10 4")


def _zip_hoodie(p):
    b = _body("long", w=27, hem=110, scoop=6); p.hood(); p.shape(b["d"])
    p.line("M60 30 V110 M54 34 V52 M66 34 V52 M40 80 l8 -6 v22 h-8 z M80 80 l-8 -6 v22 h8 z"); p.cuffs(b, 5); p.line(_hem(b, 104))


def _fleece(p):
    b = _body("long", w=28, hem=110, scoop=2); p.shape("M48 26 V15 Q60 12 72 15 V26 Z"); p.shape(b["d"])
    p.line("M60 15 V110 M32 46 H88 M66 58 h12 v10 h-12 z"); p.fuzz(b); p.cuffs(b, 4)


# ---------------------------------------------------------------- 하의
def _legs(tw=22, hem=134, out=26, lw=17, crotch=54):
    cx, wy = 60, 20
    return {"d": f"M{cx - tw} {wy} H{cx + tw} L{cx + out} {hem} H{cx + out - lw} L{cx} {crotch} L{cx - out + lw} {hem} H{cx - out} Z",
            "waist": f"M{_n(cx - tw - 0.4)} {wy + 7} H{_n(cx + tw + 0.4)}"}


def _jeans(p):
    g = _legs(); p.shape(g["d"])
    p.line(g["waist"] + " M60 27 V46 M40 28 Q42 40 51 39 M80 28 Q78 40 69 39 M63 29 q1 12 -3 16")
    p.line("M35 128 H51 M69 128 H85"); p.dot(60, 23.5, 1.5)


def _slacks(p):
    g = _legs(out=24, lw=15); p.shape(g["d"])
    p.line(g["waist"] + " M60 27 V44 M40 28 l6 10 M80 28 l-6 10 M45 30 L43 133 M75 30 L77 133")


def _chinos(p):
    g = _legs(out=27, lw=18); p.shape(g["d"]); p.line(g["waist"] + " M60 27 V46 M39 28 l8 12 M81 28 l-8 12"); p.dot(60, 23.5, 1.5)


def _cargo(p):
    g = _legs(out=28, lw=19); p.shape(g["d"])
    p.line(g["waist"] + " M60 27 V46 M40 28 Q42 38 50 38 M80 28 Q78 38 70 38 M33 70 h13 v20 h-13 z M74 70 h13 v20 h-13 z M33 76 h13 M74 76 h13")


def _joggers(p):
    g = _legs(out=22, lw=12, hem=128); p.shape(g["d"]); p.trim("M38 128 h12 v7 h-12 z M70 128 h12 v7 h-12 z")
    p.line(g["waist"] + " M56 27 v12 M64 27 v10 M41 30 l5 9 M79 30 l-5 9")


def _leggings(p):
    g = _legs(tw=19, out=19, lw=10); p.shape(g["d"]); p.line("M41 26 H79 M47 40 L44 132 M73 40 L76 132")


def _shorts(p):
    g = _legs(hem=76, out=27, lw=22, crotch=52); p.shape(g["d"])
    p.line(g["waist"] + " M60 27 V44 M40 28 Q42 38 50 38 M80 28 Q78 38 70 38 M34 71 H54 M66 71 H86")


def _skirt(p):
    p.shape("M41 20 H79 L93 104 Q60 114 27 104 Z"); p.line("M41 27 H79 M52 27 L46 108 M68 27 L74 108 M60 27 V110")


# ---------------------------------------------------------------- 원피스
def _dress(p):
    p.shape("M49 22 L38 27 L29 44 L39 50 L43 43 L45 66 L27 134 Q60 144 93 134 L75 66 L77 43 L81 50 L91 44 L82 27 L71 22 Q60 34 49 22 Z")
    p.line("M45 66 Q60 71 75 66 M52 70 L44 138 M68 70 L76 138")


def _shirt_dress(p):
    p.shape("M49 24 L36 29 L27 52 L37 58 L42 46 L43 72 L31 136 H89 L77 72 L78 46 L83 58 L93 52 L84 29 L71 24 L60 38 Z")
    p.collar(); p.line("M60 38 V136"); p.buttons(60, (48, 60, 86, 100, 114)); p.trim("M43 68 H77 V75 H43 Z")


def _knit_dress(p):
    b = _body("long", w=23, hem=138, scoop=9); p.shape(b["d"]); p.line(_neckline(b, 38)); p.knit(b); p.cuffs(b, 6); p.line(_hem(b, 131))


# ---------------------------------------------------------------- 신발 (옆모습, 앞코가 오른쪽)
def _sneakers(p):
    p.shape("M22 96 V74 Q23 64 33 64 H46 Q52 72 64 78 L88 84 Q100 87 100 96 Z"); p.sole("M20 96 H102 Q104 106 97 106 H25 Q18 106 20 96 Z")
    p.line("M84 96 Q84 88 96 88 M48 68 l8 -5 M54 73 l8 -5 M60 77 l8 -5 M22 78 H34")


def _running(p):
    p.shape("M22 94 L20 72 Q28 62 38 66 L46 66 Q54 74 66 78 L90 84 Q102 87 102 95 Z"); p.sole("M18 94 H103 Q106 100 100 106 H30 Q16 106 18 94 Z")
    p.line("M30 92 Q46 78 62 90 M38 92 Q52 82 66 92 M50 70 l7 -4 M56 74 l7 -4 M20 100 H102")


def _canvas(p):
    p.shape("M24 96 V58 H46 Q50 70 62 78 L86 84 Q98 87 98 96 Z"); p.sole("M22 96 H100 Q102 106 96 106 H26 Q20 106 22 96 Z")
    p.sole("M80 96 Q80 86 92 85 Q99 88 98 96 Z"); p.line("M22 101 H100 M44 62 l8 -3 M47 68 l8 -3 M52 73 l8 -3 M58 78 l8 -4"); p.ring(33, 70, 4)


def _loafers(p):
    p.shape("M24 96 V80 Q26 72 38 74 Q54 76 64 82 L90 88 Q100 90 100 96 Z"); p.sole("M22 96 H102 V101 H44 V106 H22 Z")
    p.line("M58 80 Q62 88 74 88 M56 84 l14 4 M24 84 Q32 80 40 84")


def _boots(p):
    p.shape("M30 96 V40 H56 V72 Q66 80 88 84 Q100 87 100 96 Z"); p.sole("M28 96 H102 V101 H48 V107 H28 Z")
    p.line("M30 48 H56 M56 72 Q46 76 44 96 M36 40 V34 Q43 30 50 34 V40")


def _sandals(p):
    p.sole("M18 92 H102 Q104 102 97 102 H24 Q16 102 18 92 Z"); p.strap("M30 92 Q30 66 40 66 Q46 78 46 92 M66 92 Q74 78 88 92 M40 66 L74 82")


def _slippers(p):
    p.sole("M18 92 H102 Q104 103 97 103 H24 Q16 103 18 92 Z"); p.shape("M56 92 Q58 72 78 74 Q92 78 96 92 Z"); p.line("M62 86 Q74 78 90 86")


def _dress_shoes(p):
    p.shape("M24 96 V78 Q26 68 38 70 Q52 72 62 80 L92 88 Q102 90 102 96 Z"); p.sole("M22 96 H104 V100 H46 V107 H22 Z")
    p.line("M52 74 Q58 86 76 88 M54 77 l8 -4 M59 81 l8 -4 M84 96 Q86 90 98 90")


def _heels(p):
    p.shape("M24 70 Q30 80 50 84 L88 92 Q101 94 101 100 H70 Q52 92 36 90 L32 108 H26 Z"); p.line("M30 78 Q44 86 62 88")


def _flats(p):
    p.shape("M22 96 Q22 82 32 82 Q44 92 70 90 Q92 88 100 94 Q102 98 96 100 H28 Q22 100 22 96 Z"); p.line("M36 86 Q52 96 78 92"); p.ring(82, 90, 2.5)


DRAW = {
    "반팔 티셔츠": _tee, "긴팔 티셔츠": _long_tee, "기능성 티셔츠": _sport_tee, "민소매": _sleeveless, "셔츠": _shirt,
    "블라우스": _blouse, "폴로": _polo, "맨투맨": _sweatshirt, "후드티": _hoodie, "니트": _knit, "터틀넥": _turtleneck,
    "가디건": _cardigan, "데님재킷": _denim_jacket, "봄버재킷": _bomber, "바람막이": _windbreaker,
    "야상·필드재킷": _field_jacket, "블레이저": _blazer, "코트": _coat, "패딩": _padding, "후드집업": _zip_hoodie,
    "플리스": _fleece,
    "청바지": _jeans, "슬랙스": _slacks, "치노팬츠": _chinos, "카고팬츠": _cargo, "조거팬츠": _joggers,
    "레깅스": _leggings, "반바지": _shorts, "스커트": _skirt,
    "원피스": _dress, "셔츠원피스": _shirt_dress, "니트원피스": _knit_dress,
    "스니커즈": _sneakers, "러닝화": _running, "캔버스화": _canvas, "로퍼": _loafers, "부츠": _boots, "샌들": _sandals,
    "슬리퍼": _slippers, "구두": _dress_shoes, "힐": _heels, "플랫슈즈": _flats,
}


def garment_svg(item, tile=TILE):
    """옷 한 벌의 정사각형 그림(SVG 문자열). st.image 에 그대로 넘길 수 있다."""
    pen = _Pen(fill_of(item.get("color")))
    draw = (DRAW.get(canonical_subcategory(item.get("subcategory")) or "")
            or DRAW.get(FALLBACK.get(item.get("category"), "")) or _long_tee)
    draw(pen)
    # 옷은 120×150 칸에, 신발은 낮고 넓게 그려져 있어 정사각형 150 안에서 자리를 맞춘다
    place = "translate(9 -5.3) scale(1.1)" if item.get("category") == "신발" else "translate(19.8 6) scale(0.92)"
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 150 150" width="320" height="320">'
            f'<rect width="150" height="150" fill="{tile}"/><g transform="{place}">{"".join(pen.parts)}</g></svg>')


def color_bar_svg(counts, width=600, height=18):
    """색 분포 띠(SVG). counts: [(색 이름 또는 '', 수)]"""
    total = sum(n for _, n in counts) or 1
    x, parts = 0.0, []
    for color, n in counts:
        w = width * n / total
        parts.append(f'<rect x="{_n(x)}" y="0" width="{_n(w)}" height="{height}" fill="{fill_of(color)}" stroke="#ffffff" stroke-width="1"/>')
        x += w
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" '
            f'preserveAspectRatio="none">{"".join(parts)}</svg>')
