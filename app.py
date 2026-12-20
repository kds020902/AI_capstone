"""AI 옷장 (Streamlit). 설정·저장소·사이드바·메뉴만 여기 두고, 각 화면은 screens/ 에 있다.

Streamlit은 버튼을 누를 때마다 이 파일을 처음부터 다시 실행한다. 실행될 때마다 App(저장소·사진 저장소·
그번에만 쓰는 캐시)을 새로 만들어 화면에 넘긴다 (screens/context.py).
"""
import sys
from pathlib import Path

import streamlit as st

from core import db
from core.config import SettingsError, cloud_settings, get_setting
from core.media import LocalMedia
from core.vision import model_status

ROOT = Path(__file__).resolve().parent
# 옛 화면으로 되돌리기 (DEPLOY.md): 설정 UI_VERSION 이 "old" 면 옷장 중심 개편 전의 화면 묶음(OLD_COSET/streamlit/screens)을 쓴다.
# screens 를 처음 불러오기 전에 정해야 해서 여기서 경로를 앞에 넣는다. 저장소·추천 규칙(core/)은 두 화면이 같이 쓴다.
OLD_UI = (get_setting("UI_VERSION") or "").strip().lower() == "old"
if OLD_UI and str(ROOT / "OLD_COSET" / "streamlit") not in sys.path:
    sys.path.insert(0, str(ROOT / "OLD_COSET" / "streamlit"))

from screens import home, kpi, profile, recommend, saved, shopping, wardrobe  # noqa: E402
from screens.common import APP_NAME, LOGO, LOGO_ICON, NAV_KEY, gender_ko  # noqa: E402
from screens.context import App, clear_recommendations  # noqa: E402
from screens.login import cloud_login_gate  # noqa: E402

UPLOAD_DIR = ROOT / "data" / "uploads"

st.set_page_config(page_title=APP_NAME, page_icon=LOGO_ICON, layout="wide")

for key, value in {
    "user_id": None,
    "active_user_id": None,
    "recommendations": None,
    "recommendation_session_id": None,
    "rec_pending": {},            # 저장이 오류로 끝난 추천: 본문 지문 → 요청 id (같은 본문을 다시 저장할 때 재사용)
    "cand_request": None,         # 구매 후보: 저장에 성공할 때까지 쓰는 등록 작업 id, 이미 올린 상품 사진
    "cand_photo": None,
    "rec_meta": None,
    "weather_cache": None,
    "ba_cards": [],      # 직접 추가: 확인 중인 사진 카드 (최대 10장)
    "ba_idx": 0,
    "ba_seq": 0,
    "ba_nonce": 0,
    "ba_more": False,
    "ba_flash": [],
    "ba_names": set(),
}.items():
    st.session_state.setdefault(key, value)

# ------------------------------------------------------------------ 저장소: 로컬(SQLite) 또는 공개 배포(Supabase)
try:
    CLOUD = cloud_settings()
except SettingsError as e:      # 반쪽 설정·Secrets 형식 오류·서비스 키 → 로컬 모드로 넘어가지 않고 멈춤
    st.error(str(e))
    st.stop()

if CLOUD:
    store, media = cloud_login_gate(CLOUD)
else:
    store, media = db, LocalMedia(UPLOAD_DIR)
    store.init_db()
app = App(store, media, cloud=CLOUD, tryon_url=get_setting("TRYON_SPACE_URL"), web_url=get_setting("WEB_TRIAL_URL"))

# ------------------------------------------------------------------ 사이드바
st.logo(LOGO, size="large", icon_image=LOGO_ICON)       # 사이드바 맨 위 (접으면 정사각형 아이콘)
if CLOUD:
    st.sidebar.caption(f"로그인: {st.session_state.get('auth_email') or '-'}")
    if st.sidebar.button("로그아웃"):
        from core import cloud_auth
        cloud_auth.sign_out(st.session_state.sb_client)
        for k in list(st.session_state.keys()):
            del st.session_state[k]
        st.rerun()
    if not app.current_user():
        st.sidebar.info("프로필에서 내 정보를 먼저 저장하세요.")
else:
    users = store.list_users()
    if users:
        options = {f"{u['name']} · {gender_ko(u['gender'])} (ID {u['id']})": u["id"] for u in users}
        labels = list(options)
        idx = next((i for i, lb in enumerate(labels) if options[lb] == st.session_state.user_id), 0)
        selected = st.sidebar.selectbox("사용자", labels, index=idx)
        st.session_state.user_id = options[selected]
    else:
        st.sidebar.info("프로필에서 사용자를 먼저 생성하세요.")

# 사용자를 바꾸면 이전 사용자의 추천·AI 분류 결과를 비운다 (안 비우면 다른 사람의 추천이 저장될 수 있음)
if st.session_state.active_user_id != st.session_state.user_id:
    st.session_state.active_user_id = st.session_state.user_id
    clear_recommendations()
    st.session_state.ba_cards = []
    st.session_state.ba_idx = 0
    st.session_state.ba_more = False
    st.session_state.ba_flash = []

if OLD_UI:
    PAGES = {"홈": home, "프로필": profile, "내 옷장": wardrobe, "오늘의 추천": recommend,
             "사기 전에 맞춰보기": shopping, "저장 코디": saved}
else:                                  # 옷장이 첫 화면. 코디 보드·추천·구매 판정·저장 코디가 옷장 다음에 온다
    from screens import board
    PAGES = {"내 옷장": wardrobe, "코디 보드": board, "오늘의 추천": recommend, "사기 전에 맞춰보기": shopping,
             "저장 코디": saved, "프로필": profile, "이용 안내": home}
    if NAV_KEY not in st.session_state:     # 처음 들어오면 옷장으로, 아직 프로필이 없으면 프로필부터
        st.session_state[NAV_KEY] = "내 옷장" if app.current_user() else "프로필"
if app.is_admin():                     # KPI(전체 합계)는 관리자 계정에만 보인다 (로컬 모드는 누구나)
    PAGES["KPI·데이터"] = kpi
if st.session_state.get(NAV_KEY) not in PAGES:   # 관리자가 아니게 됐거나 로그아웃 뒤: 없는 메뉴에 머물지 않게
    st.session_state.pop(NAV_KEY, None)
page = st.sidebar.radio("메뉴", list(PAGES), key=NAV_KEY)   # 화면 안 버튼이 key로 메뉴를 바꿀 수 있게
st.sidebar.divider()
st.sidebar.caption(f"의류 분류: {model_status()['classifier']}")
if app.web_url:
    st.sidebar.link_button("설치 없는 웹 체험판", app.web_url)

PAGES[page].render(app)
