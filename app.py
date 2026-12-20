"""AI 옷장 (Streamlit). 설정·저장소·사이드바·메뉴만 여기 두고, 각 화면은 screens/ 에 있다.

Streamlit은 버튼을 누를 때마다 이 파일을 처음부터 다시 실행한다. 실행될 때마다 App(저장소·사진 저장소·
그번에만 쓰는 캐시)을 새로 만들어 화면에 넘긴다 (screens/context.py).
"""
import sys
import threading
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parent
OLD_SCREENS = str(ROOT / "OLD_COSET" / "streamlit")      # 옷장 중심 개편 전의 화면 묶음 (screens/ 와 같은 이름의 패키지)


def _source_stamp():
    """core·screens 소스 파일의 (경로, 고친 시각, 크기) 묶음. 파일이 하나라도 바뀌면 값이 달라진다."""
    files = (p for folder in ("core", "screens", "OLD_COSET/streamlit/screens") for p in (ROOT / folder).glob("*.py"))
    return tuple(sorted((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files))


def _forget(*packages):
    """이미 불러온 모듈을 잊게 해서, 아래 import 가 지금 파일로 다시 불러오게 한다."""
    for name in [m for m in sys.modules if m.split(".")[0] in packages]:
        del sys.modules[name]


# 배포 서버(Streamlit Community Cloud)는 새 커밋을 받으면 프로세스를 다시 시작하지 않고 파일만 바꾼 채 이 파일을 다시 실행한다.
# 이미 불러온 core·screens 모듈은 옛 코드로 남아서, 새 화면(screens/board.py)이 옛 screens/common.py 를 불러
# 로그인 직후 ImportError 가 났다 (2026-12-20). 그래서 ① 소스가 바뀌었으면 다시 불러오고 ② 그래도 import 가 어긋나면
# 한 번 비우고 다시 불러온다. 여러 접속이 동시에 다시 불러오지 않게 프로세스에 하나뿐인 잠금을 sys 에 둔다.
with sys.__dict__.setdefault("_fit_import_lock", threading.RLock()):
    _stamp = _source_stamp()
    if getattr(sys, "_fit_source_stamp", _stamp) != _stamp:
        _forget("core", "screens")
    sys._fit_source_stamp = _stamp

    from core.config import get_setting

    # 옛 화면으로 되돌리기 (DEPLOY.md 3-1): 기본은 옛 화면이며 UI_VERSION="new"로만 개편판을 켠다. 저장소·추천 규칙(core/)은 같이 쓴다.
    # 경로를 screens 를 불러오기 전에 맞추고, 실행 중에 설정이 바뀌었으면 불러온 화면도 바꾼다.
    OLD_UI = (get_setting("UI_VERSION") or "").strip().lower() != "new"
    if OLD_UI != (OLD_SCREENS in sys.path):
        if OLD_UI:
            sys.path.insert(0, OLD_SCREENS)
        else:
            sys.path.remove(OLD_SCREENS)
        _forget("screens")

    for _attempt in (1, 2):
        try:
            from core import db
            from core.config import SettingsError, cloud_settings
            from core.media import LocalMedia
            from core.vision import model_status
            from screens import home, kpi, profile, recommend, saved, shopping, wardrobe
            from screens.common import APP_NAME, LOGO, LOGO_ICON, NAV_KEY, gender_ko
            from screens.context import App, clear_recommendations
            from screens.login import cloud_login_gate
            if not OLD_UI:
                from screens import board
            break
        except ImportError:
            if _attempt == 2:
                raise
            _forget("core", "screens")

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
