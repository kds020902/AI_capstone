"""KPI·데이터 (관리자 전용): 전체 사용자 합계 숫자. 개인별 기록은 보여 주지 않는다.
내 추천 기록 CSV 는 누구나 프로필 화면에서 받는다."""
from __future__ import annotations

import streamlit as st


def render(app):
    st.title("KPI · 데이터")
    user_id = st.session_state.user_id
    if not app.is_admin():             # 메뉴에서 숨기지만, 혹시 들어와도 막는다 (DB 함수도 관리자가 아니면 거부)
        st.error("관리자 계정에서만 볼 수 있어요.")
        st.stop()
    st.caption("관리자 화면 · 전체 사용자 합계" + ("" if app.cloud else " (로컬 모드는 이 컴퓨터의 모든 사용자)"),
               help="개인별 기록은 보이지 않고 합계 숫자만 보여요. 내 추천 기록 CSV는 프로필에서 받을 수 있어요.")
    k = app.store.admin_kpi_stats(user_id)
    c1, c2, c3 = st.columns(3)
    c1.metric("사용자", k["users"])
    c2.metric("추천 세션", k["sessions"])
    c3.metric("Top 3 수용률", "-" if k["top3_acceptance_rate"] is None else f"{k['top3_acceptance_rate']*100:.1f}%",
              help="코디를 1개 이상 저장한 추천 세션 ÷ 전체 추천 세션")
    c4, c5, c6 = st.columns(3)
    c4.metric("저장한 코디", k["saved_outfits"])
    c5.metric("좋아요 · 별로", f"{k['likes']} · {k['dislikes']}")
    c6.metric("등록된 옷", k["wardrobe_items"])
