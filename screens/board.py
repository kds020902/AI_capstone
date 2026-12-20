"""코디 보드: 내 옷을 직접 골라 조합하고, 비워 둔 칸은 오늘 조건에 맞춰 채운다.

점수·이유는 오늘의 추천과 같은 규칙(core/recommender.py)이 매긴다 (core/board.py 가 고른 옷만 넘겨서 부른다).
저장하거나 '오늘 입었어요'를 누를 때만 기록이 남는다: 추천 기록 표에 코디 한 줄(날씨 출처 'board')을 만들고
저장 코디·착용 기록으로 잇는다. 그래서 저장 코디 화면과 추천 로그 CSV에 함께 보인다.
"""
from __future__ import annotations

import hashlib
import json
import uuid

import pandas as pd
import streamlit as st

from core import board
from core.eligibility import temperature_context
from core.recommender import explain_score_breakdown
from core.taxonomy import PURPOSES
from screens.common import BOARD_PENDING, go_to_page, item_picture, picture_alt

BOARD_SOURCE = "board"                 # 추천 기록의 날씨 출처 칸에 남기는 값 (직접 조합한 코디)
FIT_MARK = {"ok": "", "soft": " · 목적엔 무난", "temp": " · 기온 안 맞음", "blocked": " · 목적 비추천"}
FIT_ORDER = {"ok": 0, "soft": 1, "temp": 2, "blocked": 3}


def _key(slot):
    return f"board_{slot}"


def render(app):
    st.title("코디 보드")
    user = app.need_user()
    items = app.active_items(user["id"])
    by_id = {int(x["id"]): x for x in items}
    left, right = st.columns([1, 2], gap="medium")
    with left:
        st.subheader("오늘 조건")
        weather, purpose = _conditions()
    cold, heat = float(user["cold_sensitivity"]), float(user["heat_sensitivity"])
    ctx = temperature_context(weather["temperature"], weather["apparent"], weather["rain"], purpose, cold, heat)
    _apply_pending(items, by_id, weather, purpose, cold, heat)       # 칸(위젯)을 그리기 전에 값을 넣는다
    with right:
        st.subheader("내 코디")
        if not items:
            st.info("옷장에 입는 옷이 없어요. 먼저 옷을 넣어 주세요.")
            go_to_page("내 옷장에서 옷 넣기", "내 옷장", key="board_to_wardrobe", primary=True)
            return
        pieces = _slots(app, items, by_id, ctx)
        result = board.evaluate(pieces, weather, purpose, cold, heat) if pieces else {"ok": False, "incomplete": True}
        _verdict(result, pieces, purpose)
        _actions(app, user, items, pieces, result, weather, purpose, cold, heat)


def _conditions():
    """체감온도·비·외출 목적. 오늘의 추천에서 날씨를 조회했으면 그 체감온도에서 시작한다."""
    cached = st.session_state.get("weather_cache") or {}
    data = cached.get("data") or {}
    start = float(data["apparent_temperature"]) if data.get("ok") else 15.0
    if data.get("ok"):
        st.caption(f"'오늘의 추천'에서 조회한 {cached.get('city', '')} 체감온도에서 시작했어요.")
    apparent = st.slider("체감온도", -15.0, 45.0, round(start * 2) / 2, 0.5, key="board_apparent")
    rain = st.checkbox("비가 옴", value=bool(data.get("rain")) if data.get("ok") else False, key="board_rain")
    purpose = st.selectbox("외출 목적", PURPOSES, key="board_purpose")
    return {"temperature": apparent, "apparent": apparent, "rain": rain, "later": None, **board.DETAIL_DEFAULTS}, purpose


def _set_slots(chosen):
    for slot in board.SLOTS:
        st.session_state[_key(slot)] = int(chosen[slot]["id"]) if slot in chosen else None
    st.session_state.board_notice = None


def _apply_pending(items, by_id, weather, purpose, cold, heat):
    """다른 화면(내 옷장의 '이 옷으로 코디', 저장 코디의 '보드에서 열기')이나 [빈 칸 채우기]가 넘긴 일을 처리한다."""
    todo = st.session_state.pop(BOARD_PENDING, None)
    if not todo:
        return
    fixed = [by_id[i] for i in todo["ids"] if i in by_id]
    missing = len(todo["ids"]) - len(fixed)
    if not todo.get("fill"):
        _set_slots(board.board_pieces(fixed))
        if missing:
            st.session_state.board_notice = ("warning", f"옷장에 없는 옷 {missing}벌은 빼고 올렸어요 (지웠거나 넣어 둔 옷).")
        return
    out = board.complete(items, fixed, weather, purpose, cold, heat, seed=str(todo.get("seed", "")))
    if out["ok"]:
        _set_slots(board.board_pieces(out["result"]["pieces"]))
        added = len(out["result"]["pieces"]) - len(fixed)
        st.session_state.board_notice = ("success", f"고른 옷은 그대로 두고 {added}칸을 채웠어요." if fixed and added > 0
                                         else "겉옷 없이도 충분해서 그대로 뒀어요." if fixed
                                         else "오늘 조건에 가장 잘 맞는 코디로 채웠어요.")
    else:
        _set_slots(board.board_pieces(fixed))
        st.session_state.board_notice = ("warning", "  \n".join(out["why"]))


def _slots(app, items, by_id, ctx):
    """칸 4개(겉옷 · 상의·원피스 · 하의 · 신발)를 그리고 고른 옷 목록을 돌려준다."""
    chosen = {}
    for slot in board.SLOTS:                       # 지웠거나 넣어 둔 옷이 칸에 남아 있으면 비운다
        if st.session_state.get(_key(slot)) not in by_id:
            st.session_state[_key(slot)] = None
    top = by_id.get(st.session_state[_key("상의")])
    dress = bool(top) and top["category"] == "원피스"
    if dress:
        st.session_state[_key("하의")] = None
    for col, slot in zip(st.columns(len(board.SLOTS)), board.SLOTS):
        with col:
            options = sorted(board.slot_items(items, slot), key=lambda x: (FIT_ORDER[board.fit_today(x, ctx)], x["id"]))
            ids = [None] + [int(x["id"]) for x in options]
            picked = st.selectbox(
                board.SLOT_LABEL[slot] + (" (선택)" if slot == "아우터" else ""), ids, key=_key(slot),
                disabled=slot == "하의" and dress,
                format_func=lambda i: "비워 두기" if i is None else by_id[i]["name"] + FIT_MARK[board.fit_today(by_id[i], ctx)],
                help="원피스를 골라서 하의는 필요 없어요." if slot == "하의" and dress else None)
            item = by_id.get(picked)
            if item:
                chosen[slot] = item
                st.image(item_picture(app, item), width="stretch", alt=picture_alt(item))
            else:
                st.caption("원피스라 하의는 비워 둬요." if slot == "하의" and dress else "비어 있음")
    return [chosen[s] for s in ("상의", "하의", "아우터", "신발") if s in chosen]


def _verdict(result, pieces, purpose):
    """고른 코디의 점수와 이유. 미완성이면 다음 행동을 알려 준다."""
    notice = st.session_state.pop("board_notice", None)     # 한 번만 보여 준다
    if notice:
        getattr(st, notice[0])(notice[1])
    if result.get("incomplete"):
        st.info("상의·하의·신발(또는 원피스·신발)을 고르면 점수를 볼 수 있어요. 직접 고르거나 [빈 칸 채우기]를 눌러 보세요."
                if pieces else "옷을 직접 고르거나 [빈 칸 채우기]를 누르면 오늘 조건에 맞는 코디로 시작해요.")
        return
    if not result["ok"]:
        st.warning("**이 조합은 오늘 조건에 맞지 않아요.**  \n" + "  \n".join(result["why"]))
        return
    r = result["result"]
    with st.container(border=True, key="board_verdict"):
        head = "오늘 조건에 잘 맞아요" if r["score"] >= 0.85 else "무난하게 입을 수 있어요" if r["score"] >= 0.7 \
            else "오늘 조건과는 조금 안 맞아요"
        st.markdown(f"##### 코디 점수 {r['score'] * 100:.1f}% · {head}")
        st.markdown("\n".join(f"- {x}" for x in r["reasons"]))
        for w in result["warnings"]:
            st.warning(w)
        with st.expander("점수 근거"):
            st.dataframe(pd.DataFrame(explain_score_breakdown(r["components"], purpose)), hide_index=True, width="stretch")


def _fill(items_ids, seed):
    st.session_state[BOARD_PENDING] = {"ids": items_ids, "fill": True, "seed": seed}


def _clear():
    _set_slots({})


def _record(app, user, result, weather, purpose):
    """이 코디를 추천 기록 표에 한 줄로 남기고 (세션 id, 추천 id)를 돌려준다. 같은 코디·같은 조건은 한 번만 남긴다."""
    r = result["result"]
    fields = (purpose, weather["temperature"], weather["apparent"], weather["humidity"], weather["precipitation"],
              weather["rain"], weather["wind"], BOARD_SOURCE)
    body = json.dumps([list(fields), sorted(int(p["id"]) for p in r["pieces"]), r["score"]], ensure_ascii=False, default=str)
    key = hashlib.sha256(body.encode()).hexdigest()
    done = st.session_state.setdefault("board_recorded", {})        # 지문 → (요청 id, 세션 id, 추천 id)
    request_id, sid, rid = done.get(key) or (str(uuid.uuid4()), None, None)
    if rid is None:
        done[key] = (request_id, None, None)      # 저장 응답을 못 받아도 다음에 같은 요청 id 로 다시 보낸다
        record = {"score": r["score"], "pieces": r["pieces"], "reasons": r["reasons"], "components": r["components"]}
        sid, rids = app.store.save_recommendation_session(user["id"], request_id, *fields, [record])
        rid = rids[0]
        done[key] = (request_id, sid, rid)
    return sid, rid


def _actions(app, user, items, pieces, result, weather, purpose, cold, heat):
    done = bool(result.get("ok"))
    dress = any(p["category"] == "원피스" for p in pieces)
    has = {board.slot_of(p) for p in pieces}
    empty = [s for s in board.SLOTS if s not in has and not (s == "하의" and dress)]
    with st.container(horizontal=True, gap="small"):
        st.button("빈 칸 채우기", key="board_fill", type="secondary" if done else "primary", disabled=not empty,
                  on_click=_fill, args=([int(p["id"]) for p in pieces], f"{user['id']}-board"),
                  help="고른 옷은 그대로 두고, 비어 있는 칸을 오늘 조건에 맞는 옷으로 채워요.")
        save = st.button("이 코디 저장", key="board_save", type="primary" if done else "secondary", disabled=not done)
        worn = st.button("오늘 입었어요", key="board_worn", disabled=not done,
                         help="착용 기록으로 남아요. '저장 코디'의 자주 입은 옷에 반영돼요.")
        st.button("비우기", key="board_clear", type="tertiary", disabled=not pieces, on_click=_clear)
    if save:
        sid, rid = _record(app, user, result, weather, purpose)
        app.store.save_outfit(user["id"], rid)
        app.store.complete_recommendation_session(sid)
        st.success("코디를 저장했습니다. 메뉴의 '저장 코디'에서 다시 볼 수 있어요.")
    if worn:
        _, rid = _record(app, user, result, weather, purpose)
        app.store.upsert_feedback(user["id"], rid, worn=True)
        st.success("오늘 입은 코디로 기록했습니다.")
    if done and app.tryon_url:
        st.caption("이 코디를 사람 사진에 입혀 보려면 '내 옷장 > 한번 입어보기'에서 같은 옷을 골라 주세요.")
