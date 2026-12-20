"""코디 보드: 사용자가 직접 고른 옷으로 코디를 만들 때 쓰는 계산.

점수·순위는 새로 만들지 않고 추천 규칙(core/recommender.py)을 그대로 부른다. 고른 옷이 있는 종류에는 고른 옷만
남긴 옷 목록을 넘기므로, 결과의 그 자리는 고른 옷이 되고 나머지 자리는 규칙이 채운다. 고른 옷이 오늘 조건에
안 맞으면 규칙이 기준을 완화하거나 코디를 만들지 못하는데, 그때는 어느 옷이 왜 그런지 여기서 문장으로 만든다.
(규칙의 경고는 '넘겨받은 옷 목록'을 옷장 전체로 보고 쓰는 말이라 "옷장에 없어요"가 되므로 그대로 쓰지 않는다.)
"""
from __future__ import annotations

import json

from core.eligibility import item_flags
from core.recommender import (
    NO_COMBO, OUTER_REQUIRED_AT, THICK_LEVEL, THICK_OUTER_AT, WARMTH_CONTRIB, recommend, roles,
)
from core.taxonomy import INCOMPATIBLE_PAIRS, MAIN_CATEGORIES, canonical_subcategory

SLOTS = ["아우터", "상의", "하의", "신발"]     # 보드의 칸. 원피스는 '상의' 칸에 올리고 하의 칸을 비운다
SLOT_LABEL = {"아우터": "겉옷", "상의": "상의·원피스", "하의": "하의", "신발": "신발"}
DETAIL_DEFAULTS = {"humidity": 70.0, "precipitation": 0.0, "wind": 8.0}   # 점수에 쓰지 않는 값 (수동 입력 기본값과 같음)


def slot_of(item):
    """이 옷이 올라가는 칸."""
    return "상의" if item["category"] == "원피스" else item["category"]


def slot_items(items, slot):
    """그 칸에 올릴 수 있는 옷."""
    return [x for x in items if slot_of(x) == slot and x["category"] in WARMTH_CONTRIB]


def _josa(word, with_final, without_final):
    ch = word[-1]
    if "가" <= ch <= "힣":
        return with_final if (ord(ch) - 0xAC00) % 28 else without_final
    return with_final


def _eun(word):
    return _josa(word, "은", "는")


def _pair_bad(a, b):
    sa, sb = canonical_subcategory(a.get("subcategory")), canonical_subcategory(b.get("subcategory"))
    return bool(sa and sb) and frozenset((sa, sb)) in INCOMPATIBLE_PAIRS


def _pairs(pieces):
    return [(a, b) for i, a in enumerate(pieces) for b in pieces[i + 1:] if _pair_bad(a, b)]


def fit_today(item, ctx):
    """오늘 조건에 이 옷이 맞는가: 'ok' | 'soft'(목적에 썩 맞지는 않음) | 'temp'(기온과 안 맞음) | 'blocked'(목적에 비추천)."""
    f = item_flags(item, ctx)
    if f is None:
        return "blocked"
    return "temp" if f[1] else "soft" if f[0] else "ok"


def explain(fixed, ctx, warnings=()):
    """고른 옷으로 코디를 못 만든 이유."""
    why, t = [], f"{ctx['t_filter']:.0f}"
    for p in fixed:
        f = item_flags(p, ctx)
        if f is None:
            why.append(f"{p['name']}{_eun(p['name'])} '{ctx['purpose']}'에는 추천하지 않는 옷이에요.")
        elif f[1]:
            why.append(f"{p['name']}{_eun(p['name'])} 추천 기준 {t}℃에는 맞지 않는 옷이에요.")
    for a, b in _pairs(fixed):
        why.append(f"{a['name']}{_josa(a['name'], '과', '와')} {b['name']}{_eun(b['name'])} 함께 입기 어색한 조합이에요.")
    if not why:
        why = [w for w in warnings if w != NO_COMBO]
    return why or ["이 조합으로는 코디를 완성하지 못했어요. 다른 옷을 골라 보세요."]


def notes(pieces, ctx):
    """완성된 코디에 붙이는 주의 문구 (고른 옷 기준)."""
    out, t = [], f"{ctx['t_filter']:.0f}"
    outer = next((p for p in pieces if p["category"] == "아우터"), None)
    if outer is None and ctx["t_filter"] <= OUTER_REQUIRED_AT:
        out.append(f"추천 기준 {t}℃라 겉옷이 필요해요. 겉옷 칸을 채워 보세요.")
    elif outer is not None and ctx["t_filter"] <= THICK_OUTER_AT and round(float(outer["warmth"])) < THICK_LEVEL:
        out.append(f"추천 기준 {t}℃에는 코트·패딩처럼 두꺼운 겉옷이 더 좋아요.")
    for p in pieces:
        f = item_flags(p, ctx)
        if not f:
            continue
        if f[1]:
            out.append(f"{p['name']}{_eun(p['name'])} 추천 기준 {t}℃에는 맞지 않는 옷이에요.")
        elif f[0]:
            out.append(f"{p['name']}{_eun(p['name'])} '{ctx['purpose']}'에 딱 맞는 옷은 아니에요.")
    for a, b in _pairs(pieces):
        out.append(f"{a['name']}{_josa(a['name'], '과', '와')} {b['name']}{_eun(b['name'])} 평소엔 피하는 조합이에요.")
    return out


def complete(items, fixed, weather, purpose, cold, heat, seed=0):
    """고른 옷(fixed)은 그대로 두고 빈 칸을 추천 규칙이 채운다.

    weather: {"temperature", "apparent", "rain", "later"(없어도 됨)} + 점수에 쓰지 않는 값(없으면 기본값)
    반환: {"ok": True, "result": 추천 결과, "warnings": [...], "context": {...}}
          또는 {"ok": False, "why": [...], "context": {...}}
    """
    ids = {int(p["id"]) for p in fixed}
    cats = {p["category"] for p in fixed}
    has_dress, has_separates = "원피스" in cats, bool(cats & {"상의", "하의"})

    def keep(x):
        if int(x["id"]) in ids:
            return True
        if x["category"] in cats:
            return False
        if has_dress and x["category"] in ("상의", "하의"):
            return False
        return not (has_separates and x["category"] == "원피스")

    d = {**DETAIL_DEFAULTS, **weather}
    out = recommend([x for x in items if keep(x)], d["temperature"], d["apparent"], d["humidity"], d["precipitation"],
                    d["rain"], d["wind"], purpose, cold, heat, seed=seed, later=d.get("later"), all_results=True)
    max_tops = max(1, sum(1 for p in fixed if p["category"] == "상의"))   # 상의 칸이 하나라 새로 겹쳐 입히지는 않는다
    for r in out["results"]:
        got = {int(p["id"]) for p in r["pieces"]}
        if ids <= got and sum(1 for p in r["pieces"] if p["category"] == "상의") <= max_tops:
            result = {k: v for k, v in r.items() if k != "rank"}
            return {"ok": True, "result": result, "warnings": notes(result["pieces"], out["context"]),
                    "context": out["context"]}
    return {"ok": False, "why": explain(fixed, out["context"], out["warnings"]), "context": out["context"]}


def is_complete(pieces):
    cats = {p["category"] for p in pieces}
    return "신발" in cats and ("원피스" in cats or {"상의", "하의"} <= cats)


def evaluate(pieces, weather, purpose, cold, heat):
    """직접 고른 코디의 점수. 상의·하의·신발(또는 원피스·신발)이 없으면 {"ok": False, "incomplete": True}."""
    if not is_complete(pieces):
        return {"ok": False, "incomplete": True}
    return complete(pieces, pieces, weather, purpose, cold, heat)


def board_pieces(pieces):
    """추천 결과의 옷들 → 칸마다 한 벌 {칸: 옷}. 겹쳐 입는 이너는 올리지 않는다."""
    out = {}
    for p, role in zip(pieces, roles(pieces)):
        if role != "이너":
            out.setdefault(slot_of(p), p)
    return out


def worn_counts(worn_rows):
    """착용 기록(list_worn_outfits) → {옷 id: (입은 코디 수, 마지막으로 기록한 날 'YYYY-MM-DD')}."""
    out = {}
    for row in worn_rows:
        day = str(row.get("worn_at") or "")[:10]
        for p in json.loads(row["pieces_json"]):
            n, last = out.get(int(p["id"]), (0, ""))
            out[int(p["id"])] = (n + 1, max(last, day))
    return out


def closet_summary(items):
    """옷장 한눈에: 종류별·색별 벌 수 (많은 순). → {"total", "categories": [(종류, 수)], "colors": [(색, 수)]}"""
    from core.colors import normalize_color
    cats = [(c, sum(1 for x in items if x["category"] == c)) for c in MAIN_CATEGORIES]
    colors = {}
    for x in items:
        key = normalize_color(x.get("color")) or ""
        colors[key] = colors.get(key, 0) + 1
    return {"total": len(items), "categories": [(c, n) for c, n in cats if n],
            "colors": sorted(colors.items(), key=lambda kv: (-kv[1], kv[0]))}
