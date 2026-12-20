"""저장 코디: 저장한 코디를 옷 그림과 함께 보고, 다시 보드에 올리거나 입은 날을 기록한다. 아래에 착용 기록 요약."""
from __future__ import annotations

import json

import streamlit as st

from core.board import worn_counts
from screens.common import go_to_page, item_picture, picture_alt, send_to_board

PIECE_COLUMNS = 5        # 코디 한 줄에 보여 줄 옷 그림 칸 수 (겹쳐 입기 포함 최대 5벌)
TOP_WORN = 5
BOARD_SOURCE = "board"   # screens/board.py 가 남기는 날씨 출처 (직접 조합한 코디)


def render(app):
    st.title("저장 코디")
    user = app.need_user()
    saved = app.store.list_saved_outfits(user["id"])
    if not saved:
        st.info("저장된 코디가 없습니다. '코디 보드'에서 직접 조합하거나 '오늘의 추천'에서 마음에 드는 코디를 저장해 보세요.")
        with st.container(horizontal=True, gap="small"):
            go_to_page("코디 보드로 가기", "코디 보드", key="saved_to_board", primary=True)
            go_to_page("오늘의 추천 받기", "오늘의 추천", key="saved_to_rec")
    for row in saved:
        _outfit_card(app, user, row)
    _worn_summary(app, user)


def _outfit_card(app, user, row):
    pieces = json.loads(row["pieces_json"])
    rid = row["recommendation_id"]
    direct = row.get("weather_source") == BOARD_SOURCE
    origin = "직접 조합" if direct else f"추천 {row['rank']}위"
    with st.container(border=True):
        st.markdown(f"### {row['saved_at'][:16].replace('T', ' ')} · {origin}")
        for col, p in zip(st.columns(PIECE_COLUMNS), pieces):
            with col:
                st.image(item_picture(app, p), width="stretch", alt=picture_alt(p))
        st.write(row["outfit_text"])
        weather = f"체감 {row['temperature']:.1f}℃" if direct else f"{row['temperature']:.1f}℃ · 습도 {row['humidity']:.0f}%"
        st.caption(f"{row['purpose']} · {weather} · 점수 {row['score']*100:.1f}%")   # 직접 조합은 체감온도만 정해서 만든 코디
        with st.container(horizontal=True, gap="small"):
            st.button("보드에서 열기", key=f"saved_open_{rid}", on_click=send_to_board,
                      args=([p["id"] for p in pieces],), help="이 코디를 코디 보드에 올려 옷을 바꿔 볼 수 있어요.")
            if st.button("오늘 입었어요", key=f"saved_worn_{rid}", help="착용 기록으로 남아요."):
                app.store.upsert_feedback(user["id"], rid, worn=True)
                st.toast("입은 코디로 기록했습니다.")


def _worn_summary(app, user):
    """착용 기록: '실제로 착용함'으로 남긴 코디에서 옷마다 입은 코디 수를 센다."""
    st.divider()
    st.subheader("착용 기록", help="코디 보드·저장 코디의 [오늘 입었어요]나 오늘의 추천의 '착용 후 피드백'에서 "
                                  "'실제로 착용함'으로 남긴 코디를 모아요.")
    counts = worn_counts(app.store.list_worn_outfits(user["id"]))
    items = app.active_items(user["id"])
    if not counts:
        st.caption("아직 착용 기록이 없어요. 입은 코디에서 [오늘 입었어요]를 눌러 보세요.")
        return
    worn = sorted((x for x in items if int(x["id"]) in counts), key=lambda x: (-counts[int(x["id"])][0], x["id"]))
    asleep = [x for x in items if int(x["id"]) not in counts]
    st.markdown(f"**자주 입은 옷** · 기록이 있는 옷 {len(worn)}벌")
    for col, x in zip(st.columns(TOP_WORN), worn[:TOP_WORN]):
        with col:
            n, last = counts[int(x["id"])]
            st.image(item_picture(app, x), width="stretch", alt=picture_alt(x))
            st.caption(f"**{x['name']}**  \n코디 {n}개 · 마지막 기록 {last}")
    with st.expander(f"아직 기록이 없는 옷 {len(asleep)}벌"):
        if not asleep:
            st.caption("입는 옷을 모두 한 번 이상 입었어요.")
        else:
            st.caption("옷장에는 있는데 입은 기록이 없는 옷이에요. '내 옷장'에서 [이 옷으로 코디]를 눌러 조합해 보세요.")
            st.markdown(" · ".join(x["name"] for x in asleep))
