# 기술설계서 — AI 옷장

작성 기준: 2026-11-07 (추천 규칙 v2, 화면 분리, 성능 개선 반영), 처음 작성 2026-10-20. 기능 기준은 `docs/prd.md`, 배포 절차는 `DEPLOY.md`, 분류기 평가 조건은 `docs/evaluation.md`.

## 1. 기술 스택

| 영역 | 사용 기술 | 버전 |
|---|---|---|
| 앱 화면·서버 | Python, Streamlit | Python 3.12 (배포), Streamlit 1.66.0 |
| 로그인·DB·파일 | Supabase (Auth, PostgreSQL + RLS, Storage), supabase-py | supabase 2.33.0 |
| 옷 분류 AI | PyTorch, torchvision (EfficientNet-B0) | torch 2.9.1 CPU, torchvision 0.24.1 CPU |
| 데이터 처리 | pandas, numpy, Pillow | requirements.txt 범위 |
| 날씨 | Open-Meteo API (requests) | – |
| 가상 착용 | Hugging Face ZeroGPU Space, Gradio, spaces, diffusers, transformers, CatVTON | Gradio 5.49.1, diffusers 0.41.0, transformers 5.19.0, CatVTON 공식 HF 데모 Space 판 24a6952 (2026-05-26) |
| 웹 체험판 | 순수 HTML·JavaScript (라이브러리 없음) | – |
| 로컬 모드 | SQLite, 로컬 폴더 `data/uploads/` | – |
| 시험 | pytest, Streamlit AppTest, Node.js(웹-앱 결과 비교), ruff, GitHub Actions CI (`.github/workflows/ci.yml`, PostgreSQL 16 서비스로 RLS 시험) | – |

## 2. 시스템 구조

```
[사용자 브라우저]
   │ https
   ▼
[Streamlit Community Cloud]  app.py (설정·로그인·메뉴) + screens/ (화면) + core/
   ├─ core/vision.py        옷 분류(EfficientNet-B0, CPU) · 대표색
   ├─ core/eligibility.py   온도 세 가지 · 후보 자격 · 젖음 부담
   ├─ core/recommender.py   추천 단계·점수·순위
   ├─ core/shopping.py      구매 판정
   ├─ core/weather.py ──────► Open-Meteo API
   ├─ core/cloud_auth.py ───► Supabase Auth (이메일 로그인)
   ├─ core/cloud_store.py ──► Supabase PostgreSQL (RLS)
   └─ core/media.py ────────► Supabase Storage (비공개 버킷 wardrobe)
                                   │ 10분짜리 서명 주소
[내 옷장 > 한번 입어보기 탭] ──새 창/화면 안 창──► [Hugging Face ZeroGPU Space] tryon_space/app.py (CatVTON)

[GitHub Pages] web/ ── 설치 없는 웹 체험판 (서버 없음)
```

## 3. 코드 구조

| 경로 | 역할 |
|---|---|
| `app.py` | 설정 읽기, 저장소 선택(로컬/클라우드), 사이드바, 메뉴 → 화면 연결. 맨 위에서 `core`·`screens` 소스가 바뀌었는지 보고 바뀌었으면 다시 불러옴 (배포 서버는 새 커밋을 받아도 프로세스를 다시 시작하지 않아 옛 모듈이 남음), `UI_VERSION`에 맞는 화면 묶음 선택 |
| `screens/context.py` | 한 번 그릴 때 쓰는 `App`: 저장소·사진 저장소·설정, 그번에만 쓰는 캐시(사용자 1번·옷장 1번 읽기), 목록용 작은 사진. 저장소를 감싸 옷장·체질을 바꾸는 함수(`WARDROBE_CHANGES`)를 부르면 성공·실패와 상관없이 지난 추천을 비운다(실패·응답 유실로 실제로 바뀌었는지 모를 때도). 세션마다 다른 값은 모듈 전역에 두지 않는다 (사용자끼리 섞임 방지) |
| `screens/*.py` | 화면마다 하나: `login`, `home`(메뉴 이름 '이용 안내'), `profile`, `wardrobe`, `direct_add`, `board`(코디 보드), `recommend`, `shopping`, `saved`, `kpi`, 공통 위젯 `common` (한번 입어보기 탭 내용과 사진으로 고르는 창 `tryon_picker`(확정 선택은 세션 `tryon_pick_<옷 목록 해시>`, 창 안의 임시 선택은 `tryon_draft`, 정사각형 작은 사진은 `core/media.square_jpeg`)·정보 수정 창·AI 후보 고르기, 다른 메뉴로 보내는 버튼 `go_to_page`(사이드바 메뉴 key `nav_page`), 알림 `toast`: `duration` 인자가 없는 Streamlit에서는 생략). 글자 크기·여백·버튼·안내 상자·색 기준은 `docs/ui-guide.md`, 테마 색은 `.streamlit/config.toml`(밝은·어두운 모드), 로고는 `assets/fit_logo.png`(사이드바 `st.logo`·로그인 화면)·`assets/fit_icon.png`(탭 아이콘·접힌 사이드바) |
| `core/config.py` | 설정 읽기(환경 변수 → Streamlit Secrets), 서비스 키 거부, 반쪽 설정(URL·키 중 하나만)·Secrets 형식 오류는 로컬 모드로 넘어가지 않고 멈춤(문구에 설정값 없음). '파일 없음'은 새 Streamlit은 `error_id`로만, 옛 Streamlit(1.40~)은 `FileNotFoundError` + 알려진 문구 시작으로만 판단. 옛 Streamlit이 읽기 실패를 화면에 먼저 띄우는 오류 원문(설정값이 섞일 수 있음)은 읽는 동안만 끔, Supabase 주소 정리 |
| `core/cloud_auth.py` | 가입·로그인·세션·로그아웃, 오류 문구 변환 |
| `core/db.py` / `core/cloud_store.py` | 같은 함수 이름의 두 저장소: SQLite / Supabase. 화면 코드는 `store.함수()`만 부른다. 여러 벌 한 번에 넣기 `create_wardrobe_items`(Supabase는 insert 1번), 저장 후 고치기 `update_wardrobe_item`(지운 옷 제외) |
| `core/rows.py` | 옷장 옷·구매 후보 한 줄의 값(기본값·형태)을 두 저장소가 같이 씀. SQL·권한 처리는 각 저장소에 |
| `core/media.py` | 사진 저장: `LocalMedia`(폴더) / `SupabaseMedia`(Storage, 서명 주소). `PhotoCache`(최근 쓴 순서, 크기 한도)를 세션에 두어 다시 그릴 때 사진을 다시 내려받지 않음, 목록용 작은 사진 `thumbnail_jpeg`. 이미 저장용 JPEG로 줄인 사진(`ready`)은 다시 압축하지 않음, 등록 요청 id로 이름 고정 |
| `core/batch_add.py` | 직접 추가(사진 여러 장) 계산: 10장 제한, 끝과 처음이 이어진 이동, 다음 확인 안 한 사진, 겹치지 않는 자동 이름. 화면 상태(확인 카드)는 `st.session_state.ba_cards`에 두고, 안 보이는 카드의 입력값은 카드에 따로 보관한다 (Streamlit은 화면에 없는 위젯 값을 지움) |
| `core/eligibility.py` | 온도 세 가지(실제 체감·추천 기준·두께 취향), 체감 성향 5단계 표(앱 프로필·시험·웹 체험판이 같이 씀), 옷 하나의 후보 자격(절대 금지 / 목적 완화 / 기온 완화), 젖음 부담(사용자 체크 우선). 추천·구매 판정이 같이 쓰고, 계절 계산도 같은 기온 비교를 씀 |
| `core/recommender.py`, `core/taxonomy.py`, `data/clothing_taxonomy.csv` | 추천 단계(정상 → 목적 완화 → 기온 완화 → 둘 다, 코디가 나오는 첫 단계), 점수·순위(0.02 칸 → 색 → 점수 → FNV-1a 고정 순서), 42종 규칙표(착용 범위, 절대 금지·완화 목적, 젖음 부담, 비를 막는 겉옷), 겹쳐 입기·평소 피하는 조합, 계절 계산 |
| `core/board.py` | 코디 보드 계산: 고른 옷이 있는 종류에는 고른 옷만 남긴 목록으로 `recommend(..., all_results=True)`를 불러 고른 옷이 모두 든 첫 코디를 고름(점수·순위는 규칙 그대로). 못 만든 이유·주의 문구(고른 옷 기준), 칸 배치, 착용 기록 세기, 옷장 요약 |
| `core/garment_art.py` | 사진 없는 옷의 그림: 42종 모양에 옷 색을 입힌 정사각형 SVG (`st.image`에 그대로), 색 분포 띠 |
| `core/shopping.py` | 사기 전에 맞춰보기. 후보 없는 기준 점수(`baseline`)는 같은 옷장·체질이면 후보끼리 같이 쓰고(앱은 캐시), 후보가 든 코디는 후보 자리만 후보로 좁혀 만든다(전부 만든 뒤 거르는 것과 같은 조합·순서, 웹 체험판도 같음) |
| `core/vision.py` | 분류 모델 불러오기·분류, 대표색 |
| `core/weather.py` | Open-Meteo 호출, 귀가 전 최저 기온 |
| `core/colors.py`, `core/care.py`, `core/catalog.py` | 색 이름·조화, 세탁 가이드, 스타터 옷장 |
| `core/tryon.py` | 가상 착용 옷 고르기, Space 주소 만들기 |
| `supabase/schema.sql` | 표·접근 정책·사진 버킷, 한 거래로 처리하는 DB 함수(`buy_candidate`, `save_recommendation_session`, `save_wardrobe_items`), 추천 로그 함수(`export_user_logs`), 기록 조회용 뷰(`saved_outfit_rows`, `disliked_outfit_rows`, `recommendation_log_rows`, `kpi_rows`) (여러 번 실행해도 안전) |
| `tryon_space/` | Hugging Face Space에 올리는 가상 착용 앱. 옷 사진 주소가 다른 곳으로 넘어가면 넘어갈 때마다 허용 목록을 다시 확인(최대 3번) |
| `scripts/` | 데이터 받기·학습(`open_datasets.py`, `prepare_dataset.py`, `train_classifier.py`), 웹 체험판 만들기(`build_web.py`), Supabase 점검·이전 |
| `notebooks/` | Colab 노트북: 앱 실행(`COLAB_RUN.ipynb`), CatVTON 가상 착용 시험(`CATVTON_TEST.ipynb`) |
| `web/` | 웹 체험판 (`src/closet.js` 추천 규칙·후보 자격, `src/closetnet.js` 분류 모델 계산). 규칙 숫자는 `build_web.py`가 파이썬 소스에서 뽑아 넣는다 |
| `OLD_COSET/streamlit/` | 옷장 중심 개편(2026-12-20) 전의 화면 묶음(`screens/`, `assets/`) 그대로. 설정 `UI_VERSION=old`면 `app.py`가 이 묶음을 쓴다 (저장소·규칙 `core/`는 같이 씀) |
| `tests/` | 자동 시험 (`docs/test-plan.md`) |

## 4. 데이터베이스 (Supabase PostgreSQL)

| 표 | 주요 열 | 제약 |
|---|---|---|
| `profiles` | id(=로그인 사용자), name, gender, cold_sensitivity, heat_sensitivity | id → auth.users, 계정당 1행 |
| `wardrobe_items` | user_id, name, category, subcategory, color, warmth, rain_ok, material, image_path, ai_category/ai_subcategory/ai_confidence, seasons, active, deleted, request_id, edited_at | 삭제는 deleted=1 (소프트 삭제). unique(user_id, request_id): 사진 등록을 다시 보내도 1벌. edited_at: '정보 수정'으로 고친 시각(등록 재시도가 덮어쓰지 않음) |
| `recommendation_sessions` | user_id, purpose, temperature, apparent_temperature, humidity, precipitation, rain, wind_speed, weather_source, started_at, completed_at, request_id | 추천 1회 = 1세션. unique(user_id, request_id): 같은 요청을 다시 보내도 1세션 |
| `recommendations` | user_id, session_id, rank, score, pieces_json, reasons_json, components_json | 세션당 TOP 3 |
| `saved_outfits` | user_id, recommendation_id, saved_at | unique(user_id, recommendation_id) |
| `feedback` | user_id, recommendation_id, rating(like/dislike), worn, thermal_feedback(−2~2), satisfaction(1~5) | unique(user_id, recommendation_id) |
| `purchase_candidates` | user_id, name, category, subcategory, color, warmth, rain_ok, image_path, link, deleted, request_id | unique(user_id, request_id): 다시 보내도 1개 |

- 모든 표의 `user_id`는 기본값 `auth.uid()`, auth.users 삭제 시 함께 삭제(cascade).
- 시각은 한국 시간 ISO 문자열(text)로 저장해 로컬 SQLite 형식과 맞춘다.
- 사진 참조: 로컬은 파일 경로, 클라우드는 `sb:<사용자id>/<파일명>.jpg`.
- 관리자 (2026-12-01): 표 `app_admins(user_id)`는 RLS를 켜고 정책을 두지 않아 앱이 읽지도 쓰지도 못한다. `is_admin()`·`admin_kpi()`는 `security definer` 함수로, `admin_kpi()`는 관리자가 아니면 오류(42501)를 내고 전체 합계 숫자(jsonb)만 돌려준다. 관리자는 SQL 편집기에서 이미 가입한 계정의 id로 정한다(이메일 인증을 꺼 두어 이메일로 정하면 먼저 가입한 사람이 관리자가 될 수 있음). 앱은 세션에 한 번 `is_admin`을 묻고 기억하며, 실패하면(스키마 적용 전 등) 관리자가 아닌 것으로 본다. SQLite 판 `is_admin`은 늘 참(로컬 모드는 로그인 없음), `admin_kpi_stats`는 같은 정의로 센다(`core/rows.admin_kpi_summary`).
- 여러 표를 잇는 조회·집계(저장 코디, '별로' 조합, 추천 로그 CSV, KPI 두 숫자)는 `core/db.py`의 SQL과 같은 조인을 DB 뷰로 둔다. 뷰는 `security_invoker`라 아래 표의 RLS가 그대로 적용된다(PostgreSQL 15 이상). Supabase API는 한 번에 최대 1,000줄만 돌려주므로, 목록(옷장·구매 후보·저장 코디·'별로')은 고유하고 늘어나기만 하는 id 순서로 받고 다음 쪽은 받은 마지막 id 다음부터 이어 받는다(키셋: 받는 도중 행이 추가·삭제돼도 중복·건너뜀이 없고 offset 범위 오류(416)도 없음). 끝은 쪽마다 받은 `count`(커서 뒤에 남은 줄 수)로 판단한다: 첫 쪽의 전체 개수로 끝내면 받는 도중 커서 뒤에 새로 들어온 행 때문에 원래 있던 마지막 행을 놓친다. 서버 한도가 PAGE보다 작아도 남은 줄이 있으면 이어 받는다. 추천 로그 CSV는 정렬이 복합(세션 최신순·순위, 추천 없는 세션은 NULL)이라 DB 함수 `export_user_logs()`가 jsonb 하나로 돌려준다: 한 문장이라 한 시점의 결과이고, 값 하나라 반환 줄 한도를 받지 않으며, 옷 이름 줄은 DB에서 만들어 `pieces_json`은 보내지 않는다. jsonb를 거치면 22.0이 22로 와서, SQLite에서 REAL인 열(기온·체감·습도·강수·풍속·점수)은 실수로 되돌려 CSV가 SQLite 판과 같은 문자열이 되게 한다(세션 2,000·로그 6,000줄에서 3.1MB, 0.22초, 로컬 PostgreSQL 측정).
- 여러 표를 함께 바꾸는 작업은 DB 함수 하나(= 거래 하나)로 한다. 앱은 `rpc`로 부르고, 함수는 `security invoker`라 부른 사용자의 RLS가 그대로 적용되며 사용자는 `auth.uid()`로만 정한다. 로컬 SQLite는 같은 이름의 함수가 연결 하나(거래 하나)로 같은 결과를 낸다.
  - `buy_candidate(후보 id)`: 후보 빼기 + 옷장 넣기. 이미 뺀 후보면 빈 결과 → 두 번 누르거나 응답을 못 받고 다시 눌러도 옷은 한 벌, 중간 실패 시 둘 다 그대로.
  - 사진 등록(직접 추가)·구매 후보: 카드(또는 올린 파일)마다 고정된 요청 id를 쓴다. 사진 이름도 이 id라 응답만 못 받고 다시 올리면 같은 파일을 덮어쓰고, 이미 올린 사진 경로는 다시 쓴다. DB 규칙은 두 저장소가 같다: 요청 id가 없는 행은 늘 새로, 있는 행은 같은 id 행이 없으면 넣고(새 행 넣기는 문장 하나 `on conflict do nothing`), 있으면 **아직 등록 상태 그대로일 때만** 지금 값으로 고친다(등록 시각도 그때로). 등록 상태가 아닌 행 — 지운 행(산 후보 포함)과 '정보 수정'으로 따로 고친 옷(`edited_at`) — 은 그대로 두고 충돌로 알린다(`conflicts`). 이 조건은 미리 읽은 값이 아니라 고치는 문장(UPDATE) 자체에 넣고, 실제로 바뀐 행 수로 충돌을 정한다(SQLite·`save_wardrobe_items`·구매 후보 모두). 그래서 읽은 뒤 다른 창의 '정보 수정'·지우기가 끼어들어도 덮어쓰지 않는다(실제 PostgreSQL 두 연결 시험). 알려진 제한: 같은 새 요청 id 저장 두 개가 동시에 처음 들어오면 먼저 넣은 쪽이 커밋될 때 다른 쪽은 고유 제약 오류로 끝난다(그 저장 전체가 되돌아가고, 직접 추가 화면은 '저장하지 못했어요 … 다시 눌러 주세요'). 같은 카드로 다시 저장하면 이미 있는 행을 고치고 그 id를 돌려주며 중복 행은 생기지 않는다(실제 PostgreSQL 두 연결 시험). 묶음 안에서 같은 id가 반복되면 한 행·나중 값. Supabase 판은 요청 id가 없는 행에도 그 저장에서만 쓰는 id를 붙여 돌아온 행을 응답 순서가 아니라 id로 맞춘다. 옷 여러 벌은 DB 함수 `save_wardrobe_items` 한 번(= 한 거래)으로 저장해, 중간에 실패하면 아무것도 바뀌지 않는다(SQLite 판과 같음). 구매 후보는 한 번에 한 줄이라 바뀌는 쓰기가 하나뿐이다. 직접 추가는 충돌한 카드가 있으면 '목록 쪽을 그대로 뒀다'고 알린다. 구매 후보 화면은 저장에 성공할 때까지 등록 작업 id 하나를 쓰고(이름·링크·사진을 고쳐도 같은 등록), 성공하거나 그 후보를 목록에서 지우거나 사면 끝내며, 저장소가 끝난 등록이라고 알리면(다른 창에서 지운 경우) 새 등록으로 다시 저장한다. 실패한 저장의 사진은 지우지 않는다(응답만 유실돼 실제로는 DB에 연결됐을 수 있음). 남는 사진은 버린 카드·파일당 1장을 넘지 않는다.
  - `save_recommendation_session(요청 id, 날씨·목적, 결과 목록)`: 세션 + TOP 3를 한 묶음으로. 화면은 저장이 오류로 끝난 추천의 요청 id를 **저장할 본문 전체**(세션 값 + 결과마다 점수·옷·이유·근거) 지문별로 기억했다가, 본문이 똑같을 때만 재사용한다(응답만 유실된 경우 세션 중복 방지, A→B→A도 A의 id). 결과를 모르는 요청은 **200개 한도 안에서** 다른 추천이 성공해도 잊지 않고 기억하며(넘치면 가장 오래된 것부터 잊어, 그 요청을 다시 누르면 세션이 하나 더 생길 수 있음), 그 요청이 성공하면 그것만 지운다. 본문이 하나라도 다르면 새 id라 DB가 돌려준 추천 id는 늘 화면 내용과 같은 기록이다. 정상 저장 뒤 다시 누르면 새 세션.

### 관계 (ER 다이어그램)

```mermaid
erDiagram
    AUTH_USERS["auth.users (로그인 계정, Supabase Auth)"] {
        uuid id PK "로그인 사용자 id"
    }
    PROFILES["profiles (프로필)"] {
        uuid id PK,FK "= auth.users.id"
        text name "이름"
    }
    WARDROBE_ITEMS["wardrobe_items (옷장)"] {
        bigint id PK
        uuid user_id FK "→ auth.users"
        text name "옷 이름"
        text subcategory "세부분류 (42종)"
        text image_path "사진 경로 → Storage"
    }
    PURCHASE_CANDIDATES["purchase_candidates (구매 후보)"] {
        bigint id PK
        uuid user_id FK "→ auth.users"
        text name "이름"
        text subcategory "세부분류"
        text image_path "사진 경로 → Storage"
    }
    RECOMMENDATION_SESSIONS["recommendation_sessions (추천 요청)"] {
        bigint id PK
        uuid user_id FK "→ auth.users"
        text purpose "외출 목적"
    }
    RECOMMENDATIONS["recommendations (추천 결과 TOP 3)"] {
        bigint id PK
        uuid user_id FK "→ auth.users"
        bigint session_id FK "→ recommendation_sessions"
        int rank "순위 1~3"
        text pieces_json "코디 옷 목록 (옷 id 포함, JSON)"
    }
    SAVED_OUTFITS["saved_outfits (저장 코디)"] {
        bigint id PK
        uuid user_id FK "→ auth.users"
        bigint recommendation_id FK "→ recommendations"
    }
    FEEDBACK["feedback (피드백)"] {
        bigint id PK
        uuid user_id FK "→ auth.users"
        bigint recommendation_id FK "→ recommendations"
        text rating "좋아요/별로"
    }
    STORAGE_OBJECTS["storage.objects (사진 파일, wardrobe 버킷)"] {
        text name PK "경로: 사용자id/파일이름"
    }

    AUTH_USERS ||--|| PROFILES : "1:1 프로필"
    AUTH_USERS ||--o{ WARDROBE_ITEMS : "1:N 옷"
    AUTH_USERS ||--o{ PURCHASE_CANDIDATES : "1:N 구매 후보"
    AUTH_USERS ||--o{ RECOMMENDATION_SESSIONS : "1:N 추천 요청"
    RECOMMENDATION_SESSIONS ||--o{ RECOMMENDATIONS : "1:N (최대 3)"
    RECOMMENDATIONS ||--o| SAVED_OUTFITS : "1:0..1 저장"
    RECOMMENDATIONS ||--o| FEEDBACK : "1:0..1 피드백"
    RECOMMENDATIONS }o..o{ WARDROBE_ITEMS : "pieces_json 안의 옷 id (FK 아님)"
    WARDROBE_ITEMS |o..o| STORAGE_OBJECTS : "image_path (FK 아님)"
    PURCHASE_CANDIDATES |o..o| STORAGE_OBJECTS : "image_path (FK 아님)"
```

- 실선 = 외래키(FK), 점선 = 값으로만 연결(FK 아님). 모든 표의 `user_id` → auth.users 선은 그림을 단순하게 하려고 생략했다.
- auth.users ─ profiles **1:1**, auth.users ─ wardrobe_items·purchase_candidates·recommendation_sessions **1:N**, 세션 ─ recommendations **1:N(최대 3)**, recommendations ─ saved_outfits·feedback **1:0..1** (고유 제약).
- recommendations ↔ wardrobe_items 는 FK가 아니라 `pieces_json` 안의 옷 id(추천 당시 옷 정보 그대로)로 연결한다. 옷을 지워도(소프트 삭제) 저장 코디가 깨지지 않게 하려는 것이고, 대신 DB가 연결을 보장하지는 않는다.
- 사진 파일은 비공개 Storage `wardrobe` 버킷에 "사용자id/파일이름"으로 두고 표에는 경로만 둔다.
- 로컬 SQLite(`core/db.py`)는 같은 구조이고, auth.users·profiles 대신 `users` 표 하나(정수 id)를 쓴다.

## 5. 인증·인가·보안

| 항목 | 설계 |
|---|---|
| 로그인 | Supabase Auth 이메일+비밀번호. 브라우저 세션마다 클라이언트 1개(`st.session_state`)를 두어 사용자끼리 섞이지 않게 함. 만료 토큰은 자동 갱신. 사진 캐시도 세션에 두고, 경로의 사용자 id가 본인일 때만 읽음 |
| 표 접근 | 모든 표 RLS 켬. 정책: `user_id = auth.uid()`. 하위 표(추천·저장·피드백)는 부모 행도 본인 것인지 추가 확인. 비로그인(anon) 역할은 표 권한 없음 |
| 사진 | 비공개 버킷 `wardrobe`, 파일당 5MB, jpg/png/webp. 첫 폴더가 본인 id인 경로만 읽기·쓰기·삭제 |
| 키 | 앱에는 공개 키(publishable)만. service_role/secret 키가 들어오면 실행 거부. 예전 anon 키(2026년 말까지 폐지 예정)는 받아 주되 서버 기록에 바꾸라는 경고 |
| 비밀 설정 | Streamlit Secrets / Hugging Face Space Variables에만 둔다. 저장소에는 `.streamlit/secrets.toml.example`만 있고 실제 파일은 `.gitignore` |
| 가상 착용 | 옷 사진은 10분짜리 서명 주소로만 전달. Space는 허용 호스트(`ALLOWED_GARMENT_HOSTS`)의 https 주소만 받고, 다른 주소로 넘기는 응답(리다이렉트)은 저절로 따라가지 않고 넘어갈 때마다 허용 목록을 다시 확인 (최대 3번). 사람 사진은 AI 옷장에 저장하지 않고, Space 임시 파일은 1시간이 지나면 정리 |
| 업로드 | Streamlit 업로드 최대 20MB, 저장 전 긴 변 1280px JPEG로 줄임 (사진 방향 보정 포함) |

## 6. 외부 API

| API | 호출 | 쓰는 값 |
|---|---|---|
| Open-Meteo `GET https://api.open-meteo.com/v1/forecast` | 위도·경도, `current`, `hourly`, `forecast_days=2`, `timezone=auto` | 기온, 체감온도, 습도, 강수, 비, 풍속 / 시간별 기온·체감온도 |
| Supabase Auth | `sign_up`, `sign_in_with_password`, `get_session`, `sign_out` | 로그인 사용자 |
| Supabase PostgREST | 표 조회·추가·수정·upsert | 4절 표 |
| Supabase Storage | upload, download, create_signed_url, remove | 옷 사진 |
| Hugging Face Space | 주소 쿼리 `?garment=…&kind=upper&garment2=…&kind2=lower` | Space가 옷 사진을 미리 채움 |

## 7. AI 구성

### 옷 분류 모델 (직접 학습)
- EfficientNet-B0(ImageNet 사전학습) + Dropout 0.3 + Linear 1280→42. 약 406만 파라미터.
- 학습: 마지막 2개 블록과 분류층만 재학습, AdamW, 클래스 가중치 1/√장수, label smoothing 0.1, 15 에폭. 증강은 좌우 반전본 + 무작위 변형본 1벌(90·180·270도 회전, ±20도 기울기, 자르기, 밝기·색, 흐림, `--aug-copies 1`).
- 데이터 37,753장 = 학습 32,626 + 검증 5,127. 종류별 최소 400장(플리스 407, 야상 415, 나머지 600장 이상). 검증 정확도 83.3%, 클래스 평균 81.7%.
- 사진이 적던 13종 보충 2,645장(`data/extra_weak_classes.csv`, 출처 `extra`)은 학습에만 넣어 검증은 이전 모델과 같은 사진으로 비교한다.
- 휴대폰 사진 시험 192장 (학습·검증에 안 씀, `data/grigorev_relabel.csv`의 `split=test`): 앱과 같은 원본 입력 **63.5%**, 상위 3개 88.5%, 대분류 92.2%. JPEG 품질 92로 다시 저장한 사진(예전 기록의 조건)은 65.1%. 90·180·270도 돌아간 사진은 45~49% (품질 92 조건). 조건과 과거 모델 비교는 `docs/evaluation.md`. 검증 정확도는 학습용으로 가공한 검증 사진 기준이고, 웹 체험판 정확도는 따로 재지 않았다.
- 추론: 224×224, ImageNet 정규화, softmax → 상위 3개 후보(세부분류·대분류·확신도)와 1등 확신이 70%(`core/vision.py`의 `SURE_CONFIDENCE`, 웹 체험판과 같음) 이상인지. 대분류는 규칙표로 정한다.
- 파일: `models/clothing_classifier.pt`. 웹 체험판은 fp16 가중치(배치정규화를 conv에 합침)를 순수 JS로 계산.

### 가상 착용 (외부 공개 모델, 학습 안 함)
- CatVTON (Stable Diffusion 1.5 인페인팅 기반, CC BY-NC-SA 4.0).
- 처리: 옷 사진 받기 → DensePose·SCHP로 입힐 영역 마스크 → 사람 없음 검사 → CatVTON 생성 → 안전 필터 → 결과.
- 기본 768×1024, 단계 20/30/50. 2벌이면 상의→하의 순서로 두 번.
- ZeroGPU: `@spaces.GPU(duration=…)`로 요청 때만 GPU 사용. 예약 시간은 단계 수 × `TRYON_SEC_PER_STEP`(기본 1.0초) + 20초, 최대 120초.

## 8. 설정값

| 위치 | 이름 | 설명 |
|---|---|---|
| Streamlit Secrets | `SUPABASE_URL` | 프로젝트 주소 (대시보드 주소를 넣어도 자동 변환) |
| 〃 | `SUPABASE_KEY` | 공개 키 |
| 〃 | `TRYON_SPACE_URL` | (선택) 가상 착용 Space 페이지 주소 |
| 〃 | `WEB_TRIAL_URL` | (선택) 웹 체험판 주소 |
| 〃 | `UI_VERSION` | (선택) `old`면 옷장 중심 개편 전 화면으로 연다. 지우면 새 화면 |
| Space Variables | `ALLOWED_GARMENT_HOSTS`, `TRYON_SEC_PER_STEP`, `TRYON_SIZE` | 허용 호스트, GPU 예약 계산값, 처리 해상도 |

`SUPABASE_URL`·`SUPABASE_KEY`가 없으면 로컬 모드(로그인 없음, SQLite)로 동작한다.

## 9. 배포

| 대상 | 방식 |
|---|---|
| 앱 | Streamlit Community Cloud, GitHub `main` / `app.py`, Python 3.12. `main`에 push하면 자동 재배포. 리눅스에서는 CPU 전용 PyTorch 휠을 직접 받는다 (`requirements.txt`) |
| DB·로그인·사진 | Supabase 프로젝트에 `supabase/schema.sql` 실행, 이메일 인증 끔 |
| 가상 착용 | Hugging Face ZeroGPU Space에 `tryon_space/` 파일 3개 업로드 |
| 웹 체험판 | GitHub Actions `.github/workflows/pages.yml` → GitHub Pages (`web/` 변경 시 자동, 처음은 수동 실행) |
| 자동 시험 | GitHub Actions `.github/workflows/ci.yml`: main push·PR마다 ruff + pytest (Python 3.12, Node 22, PostgreSQL 16). 비밀값 없이 가짜 Supabase로 시험 |

무료 한도·잠들기·사용량 제한은 `DEPLOY.md` 5절.

## 10. 알려진 기술 과제

- 화면을 다시 그릴 때 Supabase 호출을 줄였다 (내 옷장: DB 6번 + 사진 30장 → DB 2번 + 사진 0장, 요청마다 지연을 넣은 가짜 Supabase에서 6.9초 → 0.4초). 배포 주소에서는 화면 전환 약 1초, 사진 저장 1.2초, 추천 1.7초 (2026-11-07, 11-02에는 옷 저장 후 목록 12.2초). 서버가 깨어난 직후의 첫 AI 분류 시간은 재지 않았다.
- '샀어요'는 SQLite에서는 한 거래로 처리하지만, Supabase(REST)는 여러 요청을 한 거래로 묶을 수 없어 후보를 먼저 빼는 데 성공한 요청만 옷장에 넣고 실패하면 되돌린다. 되돌리기까지 실패하면 후보가 빠진 채 남을 수 있다 (옷이 두 벌 들어가는 것보다 낫다고 봄).
- 추천 점수의 실험값(날씨 0.7 / 젖음 0.3, 신발 0.5 / 하의 0.3 / 겉옷 0.2)은 사용자 시험 결과로 다시 정한다.
- 앱 안 창(`*.hf.space`)에서는 Hugging Face 방문자 확인 정보가 전달되지 않아 ZeroGPU 사용량이 방문자 각자 기준인지 확인되지 않았다. 앱은 새 창을 권장한다.
