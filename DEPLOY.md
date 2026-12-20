# AI 옷장 무료 공개 배포 안내

PC나 Colab을 켜 두지 않아도 되는 무료 서비스만 씁니다. 비용이 드는 설정(유료 요금제, 유료 GPU, 크레딧)은 쓰지 않습니다.

| 역할 | 서비스 (무료) | 주소 |
|---|---|---|
| 앱 (입구 주소) | Streamlit Community Cloud | `https://<앱이름>.streamlit.app` |
| 로그인 · DB · 옷 사진 | Supabase Free | 앱이 안에서만 사용 |
| 가상 착용(한번 입어보기) | Hugging Face ZeroGPU Space | 내 옷장의 '한번 입어보기' 탭에서 새 창 또는 화면 안 창으로 열림 (`https://huggingface.co/spaces/<아이디>/<이름>`) |
| 설치 없는 웹 체험판 (선택) | GitHub Pages | `https://kds020902.github.io/AI_capstone/` |

사용자는 **앱 주소 하나**로 들어와 가입·로그인하고, 옷장·추천·구매 후보·KPI·가상 착용을 모두 그 안에서 씁니다.
각 사용자의 데이터와 사진은 Supabase의 행 단위 보안(RLS)으로 본인만 읽고 쓸 수 있습니다.

설정이 없으면 앱은 예전처럼 **로컬 모드**(로그인 없음, `data/ai_wardrobe.sqlite3` + `data/uploads/`)로 동작합니다.

---

## 1. Supabase (로그인 · DB · 사진)

1. <https://supabase.com> 에 가입하고 **New project** (Free). 지역은 `Northeast Asia (Seoul)` 권장. DB 비밀번호는 따로 적어 둡니다.
2. 왼쪽 **SQL Editor → New query** 에 저장소의 `supabase/schema.sql` 내용을 전부 붙여 넣고 **Run**.
   - 표 7개, 사용자별 접근 정책(RLS), 비공개 사진 버킷 `wardrobe`(파일당 5MB, jpg/png/webp), 한 거래로 처리하는 DB 함수 3개(`buy_candidate` '샀어요', `save_recommendation_session` 추천 기록, `save_wardrobe_items` 사진 여러 장 등록), 추천 로그 CSV 함수(`export_user_logs`), 옷의 '정보 수정' 시각 열(`edited_at`), 기록 조회용 뷰 4개(저장 코디·'별로'·추천 로그·KPI, PostgreSQL 15 이상 필요 — 새 Supabase 프로젝트는 해당)가 만들어집니다.
   - 여러 번 실행해도 안전합니다.
   - **이미 배포한 프로젝트도 `schema.sql` 이 바뀌면 다시 Run 한 뒤에 새 코드를 배포(push)합니다.** 2026-11-09 코드부터 앱이 위 DB 함수·뷰와 요청 id 열을 쓰므로, 다시 실행하지 않으면 '샀어요'·추천 저장·사진 등록·저장 코디·KPI 화면이 오류가 납니다.
3. **Authentication → Sign In / Providers → Email** 에서 **Confirm email 을 끕니다.**
   - Supabase 기본 메일 발송은 프로젝트 팀원 주소로만 보내고 시간당 2통으로 제한돼 있어서, 켜 두면 다른 사람은 가입 인증 메일을 받을 수 없습니다.
   - 끄면 가입 즉시 로그인됩니다. 대신 아무 이메일 주소로나 가입할 수 있고, 비밀번호 찾기 메일도 보낼 수 없습니다(앱에도 그 기능은 없음).
   - 인증 메일이 꼭 필요하면 무료 SMTP 서비스를 따로 가입해 **Authentication → Emails → SMTP Settings** 에 연결합니다. 앱은 두 경우 모두 지원합니다(켜져 있으면 "인증 링크를 확인해 주세요" 안내).
4. **Project Settings → API Keys** 에서 두 값을 복사합니다.
   - Project URL: `https://abcd1234.supabase.co`
   - **publishable** 키(`sb_publishable_...`). 없으면 같은 화면에서 만듭니다.
   - 예전 **anon public** 키(`eyJ...`)는 쓰지 않습니다. Supabase가 2026년 말까지 예전 키(anon·service_role)를 없앨 예정입니다. 앱은 아직 받아 주지만 서버 기록(Logs)에 바꾸라는 경고를 남깁니다.
   - `service_role` / `secret` 키는 쓰지 않습니다. 모든 사용자 데이터를 열 수 있는 키라서 앱에 넣으면 앱이 멈추고 안내합니다.
   - **이미 anon 키로 배포했다면** 이 순서로 바꿉니다. 순서를 바꾸면 그 사이 앱이 멈춥니다.
     1. Streamlit 앱 → Settings → Secrets 의 `SUPABASE_KEY` 를 publishable 키로 바꾸고 저장
     2. 앱이 다시 켜지면 로그인·옷 목록이 되는지 확인 (Logs 에 예전 키 경고가 없어야 함)
     3. 그다음 Supabase **Settings → API Keys** 에서 예전 키(legacy anon·service_role)를 끕니다

5. **관리자 계정 정하기 (KPI 화면)** — KPI(전체 사용자 합계)는 관리자로 정한 계정에만 보입니다 (2026-12-01).
   1. 위 2번의 `schema.sql` 을 다시 **Run** 합니다 (관리자 표 `app_admins`, 함수 `is_admin`·`admin_kpi` 가 생김).
   2. 배포 앱의 **회원가입**에서 관리자로 쓸 계정을 보통 계정처럼 만듭니다. 이메일은 형식이 맞아야 하고(예: `testdb@test.com`), 비밀번호는 남이 짐작할 수 없게 정합니다. 비밀번호를 저장소·문서·대화에 적지 않습니다.
   3. **SQL Editor** 에서 그 계정을 관리자로 정합니다 (이메일만 바꿔서 실행):
      ```sql
      insert into public.app_admins (user_id)
      select id from auth.users where email = 'testdb@test.com'
      on conflict do nothing;
      ```
      이미 가입한 계정의 id 로 정하므로, 나중에 누가 같은 이메일로 가입을 시도해도 관리자가 되지 않습니다.
   4. 관리자 계정으로 **다시 로그인**하면 사이드바에 'KPI·데이터'가 보입니다. 일반 계정에는 이 메뉴가 없고, 함수도 거부합니다.
   - 관리자 해제: `delete from public.app_admins where user_id = (select id from auth.users where email = '...');`
   - 관리자 화면은 전체 합계 숫자만 보여 주고 개인별 기록은 보여 주지 않습니다. 각 사용자의 추천 기록 CSV 는 본인 프로필 화면에서 받습니다.

### (선택) 실제 프로젝트 점검

앱에서 시험용 계정 두 개를 가입해 둔 뒤, PC에서:

```bash
set SUPABASE_URL=https://abcd1234.supabase.co      # macOS/Linux 는 export
set SUPABASE_KEY=<publishable 키 (sb_publishable_...)>
python scripts/check_supabase.py --email-a test1@example.com --email-b test2@example.com
```

저장·추천 한 묶음 저장(같은 요청은 한 번만)·피드백·CSV·사진 올리기/서명 주소·'샀어요'(두 번 눌러도 한 벌)와 "B가 A의 데이터·사진을 못 읽고 못 바꾸는지"를 확인하고, 시험 데이터는 지웁니다. DB 함수가 없으면(스키마를 다시 실행 안 함) 여기서 실패합니다.

### (선택) 로컬 데이터 옮기기

```bash
python scripts/migrate_to_supabase.py --list                       # 로컬 사용자 목록
python scripts/migrate_to_supabase.py --user-id 1 --email me@example.com
```

옮길 계정으로 앱에서 먼저 가입해 두세요. 비밀번호는 실행 중에 묻습니다.

---

## 2. Hugging Face ZeroGPU Space (가상 착용)

> 조건: Hugging Face 무료 계정은 **이메일 인증을 마치고 가입한 지 30일이 지나야** ZeroGPU Space를 만들 수 있습니다 (계정당 2개까지).
> 무료 계정은 일반 CPU Gradio Space는 만들 수 없고, ZeroGPU Space만 무료입니다. 조건이 안 되면 가상 착용 없이 배포해도 나머지 기능은 그대로 동작합니다 (버튼만 숨겨짐).

1. <https://huggingface.co/new-space> 에서
   - Space name: 예) `ai-closet-tryon`
   - SDK: **Gradio**, Hardware: **ZeroGPU**, Visibility: **Public**
2. 만든 Space의 **Files → Add file → Upload files** 로 저장소의 `tryon_space/` 안 파일 3개(`app.py`, `requirements.txt`, `README.md`)를 올립니다. 나중에 `tryon_space/` 파일이 바뀌면(예: 2026-11-07 옷 사진 주소 리다이렉트 확인 추가) 같은 방법으로 다시 올려야 Space에 적용됩니다.
   `README.md` 맨 위 설정(파이썬 3.12, Gradio 5.49.1)이 그대로 적용됩니다.
3. **Settings → Variables and secrets → New variable**
   - `ALLOWED_GARMENT_HOSTS` = `abcd1234.supabase.co` (내 Supabase 주소의 호스트만)
4. 처음 시작할 때 CatVTON 코드와 모델(약 5~6GB)을 받느라 10~20분 걸릴 수 있습니다. **Logs** 탭에서 `Running on` 이 보이면 준비 완료.
5. Space 페이지에서 사람 사진 + 옷 사진으로 한 번 실행해 보고, Logs 의 `GPU 사용 n초` 를 확인합니다.
   단계당 시간이 1초보다 훨씬 짧으면 `TRYON_SEC_PER_STEP` 변수를 줄입니다 (예: `0.4`). GPU 예약 시간이 짧을수록 대기 순서가 빨라지고, 남은 사용량이 적은 방문자도 실행할 수 있습니다.

| 변수 | 기본값 | 설명 |
|---|---|---|
| `ALLOWED_GARMENT_HOSTS` | `.supabase.co` | 옷 사진을 받아 올 수 있는 호스트 |
| `TRYON_SEC_PER_STEP` | `1.0` | GPU 예약 시간 계산값 (단계당 초) |
| `TRYON_SIZE` | `768x1024` | 처리 해상도 |

---

## 3. Streamlit Community Cloud (앱)

1. <https://share.streamlit.io> 에 GitHub 계정(`kds020902`)으로 로그인하고 저장소 접근을 허용합니다.
2. **Create app → Deploy a public app from GitHub**
   - Repository `kds020902/AI_capstone`, Branch `main`, Main file path `app.py`
   - App URL: 원하는 이름 (예: `ai-closet-anyang`)
3. **Advanced settings**
   - Python version: **3.12**
   - Secrets: 아래 형식으로 붙여 넣기 (`.streamlit/secrets.toml.example` 참고)

     ```toml
     SUPABASE_URL = "https://abcd1234.supabase.co"
     SUPABASE_KEY = "sb_publishable_..."
     TRYON_SPACE_URL = "https://huggingface.co/spaces/<아이디>/ai-closet-tryon"   # 선택
     WEB_TRIAL_URL = "https://kds020902.github.io/AI_capstone/"                   # 선택
     ```
4. **Deploy**. 첫 설치(PyTorch CPU 포함)에 몇 분 걸립니다.
5. Supabase **Authentication → URL Configuration → Site URL** 에 앱 주소를 넣어 둡니다 (인증 메일을 쓸 때 필요).

### 3-1. 옛 화면으로 되돌리기

2026-12-20에 화면을 옷장 중심으로 바꿨습니다 (내 옷장이 첫 화면, 코디 보드 추가). 문제가 있으면 코드를 되돌리지 않고 화면만 예전으로 돌릴 수 있습니다.

1. Streamlit Community Cloud → 앱 → **Settings → Secrets** 에 한 줄 추가: `UI_VERSION = "old"` → Save (앱이 다시 시작됩니다).
2. 메뉴가 `홈 → 프로필 → 내 옷장 → 오늘의 추천 → 사기 전에 맞춰보기 → 저장 코디` 로 돌아오면 된 것입니다. 로컬에서는 환경 변수 `UI_VERSION=old` 로 실행합니다.
3. 새 화면으로 돌아가려면 그 줄을 지웁니다.

- 옛 화면 묶음은 `OLD_COSET/streamlit/` 에 개편 전 그대로 있습니다. 데이터(DB·사진)와 추천 규칙은 두 화면이 같이 쓰므로, 새 화면에서 저장한 코디도 옛 화면의 저장 코디에 보입니다 (옛 화면에서는 코디 보드에서 만든 코디도 '추천 1위'로 표시됩니다).
- 이번 변경은 표·뷰·DB 함수를 바꾸지 않아 `schema.sql` 을 다시 적용하지 않아도 됩니다.
- 코드까지 되돌리려면 이 변경의 커밋을 `git revert` 합니다 (개편 전 커밋: `49318e7`).

비밀 값은 이 Secrets 화면과 Supabase·Hugging Face 설정 화면에만 넣습니다. 저장소에는 예시 파일만 있고, `.streamlit/secrets.toml` 은 `.gitignore` 에 들어 있습니다.

---

## 4. 웹 체험판 (GitHub Pages, 선택)

1. 저장소 **Settings → Pages → Build and deployment → Source** 를 **GitHub Actions** 로 바꿉니다.
2. 저장소 **Actions** 탭 → **웹 체험판 배포 (GitHub Pages)** → **Run workflow** 를 한 번 누릅니다.
   그다음부터는 `main` 의 `web/` 이 바뀔 때마다 `.github/workflows/pages.yml` 이 자동으로 다시 배포합니다.
3. 주소: `https://kds020902.github.io/AI_capstone/` → 앱 Secrets 의 `WEB_TRIAL_URL` 에 넣으면 앱 사이드바에 링크가 생깁니다.

웹 체험판은 서버 없이 브라우저에서만 돌아갑니다 (로그인·저장 없음, 날씨 직접 입력).

---

## 5. 무료 사용 한도 (2026년 10월 문서 기준, 바뀔 수 있음)

| 서비스 | 한도 | 넘거나 쉬면 |
|---|---|---|
| Streamlit Community Cloud | 메모리 최대 약 2.7GB, CPU 최대 2코어 (이 앱은 분류 모델을 올린 상태로 약 0.4~0.5GB 사용) | **12시간 방문이 없으면 잠듦.** 아무 방문자나 "Yes, get this app back up!" 을 누르면 다시 켜짐 (켜지는 데 잠시 걸림, 저장된 데이터는 Supabase 에 있어 그대로) |
| Supabase Free | DB 500MB, 파일 1GB, 전송량 5GB/월, 월 사용자 5만 명, 무료 프로젝트 2개 | **1주일 동안 활동이 없으면 프로젝트가 일시 정지.** 소유자가 대시보드에서 다시 켜야 앱 로그인이 됨 (데이터는 유지) |
| Hugging Face ZeroGPU | 방문자 하루 GPU 사용량: 비로그인 2분(인터넷 주소(IP)당), 무료 계정 로그인 5분. 첫 사용 24시간 뒤 다시 채워짐. 대기열 있음 (아래 참고) | 다 쓰면 "오늘 쓸 수 있는 무료 GPU 사용량을 다 썼어요" 안내. 오래(약 48시간) 안 쓰면 Space가 잠들고 다음 방문 때 다시 켜짐(몇 분) |
| GitHub Pages | 공개 저장소 무료 | 잠들지 않음 |

가상 착용 사용량에서 꼭 알아 둘 점
- **"새 창(Hugging Face)에서 열기"(권장)**: Hugging Face 페이지가 방문자 확인 정보를 Space에 넘겨 주므로 **방문자 각자의 사용량**으로 실행됩니다 (비로그인은 인터넷 주소(IP)당 2분이라 학교 와이파이처럼 같은 주소를 쓰는 사람끼리 나눠 쓰고, 로그인하면 계정당 5분). 옷 사진 주소는 새 창에도 그대로 넘어갑니다(10분 동안 유효).
- **앱 안 창(`*.hf.space`)**: Gradio 는 부모 페이지가 `huggingface.co` 일 때만 방문자 확인 정보를 받아 오므로, AI 옷장 앱 안에서는 그 정보가 없습니다. 이때 사용량을 어떻게 세는지는 공식 문서에 없고, `spaces` 패키지는 이 경우 "Space app has reached its GPU limit" 을 낼 수 있게 되어 있어 **여러 방문자가 한도를 함께 쓸 수 있습니다.** 실제 배포 후 확인이 필요해서 앱은 새 창을 먼저 권합니다.
- 실행하려면 시작할 때 예약 시간(기본: 1벌·30단계 약 50초)만큼 사용량이 남아 있어야 합니다 (`spaces` 패키지 기준: "requested vs. left").
- AI 옷장 서버가 대신 GPU를 호출하지 않습니다. Space 주인 계정의 사용량을 쓰는 구조가 아닙니다.

---

## 6. 개인정보 · 사진 보관

- 옷 사진: Supabase 비공개 버킷 `wardrobe/<사용자 id>/` 에 저장 (긴 변 1280px JPEG로 줄여 저장). 본인만 읽을 수 있고, 가상 착용 때만 10분짜리 서명 주소로 Space에 넘깁니다.
- 사람 사진: AI 옷장에는 저장하지 않습니다. 가상 착용 Space가 처리 중에만 쓰고, Gradio 임시 파일은 30분마다 정리해 만든 지 1시간이 넘은 것을 지웁니다 (최대 약 1시간 반 보관).
- 옷을 "삭제"하면 목록에서 숨겨지고(기존과 같은 소프트 삭제) 추천 기록은 유지됩니다. 계정과 데이터를 완전히 지우려면 Supabase 대시보드에서 소유자가 사용자를 삭제합니다 (사진 파일은 Storage 에서 해당 폴더 삭제).

---

## 7. 문제 해결

| 증상 | 확인할 것 |
|---|---|
| 앱이 "service_role/secret 키가 들어 있어요" 로 멈춤 | Secrets 의 `SUPABASE_KEY` 를 publishable 키(`sb_publishable_...`)로 교체 |
| `schema.sql` 실행 중 `cannot change name of view column` / `cannot drop columns from view` | 같은 이름인데 열이 다른 옛 실험판 뷰가 있음. SQL Editor에서 `select pg_get_viewdef('public.<뷰 이름>')` 로 정의를 확인하고, 이 저장소 뷰(`saved_outfit_rows`·`disliked_outfit_rows`·`recommendation_log_rows`·`kpi_rows`)가 아니면 그 뷰만 `drop view public.<뷰 이름>;` (CASCADE 없이, 다른 것이 쓰면 오류로 멈춤) 한 뒤 `schema.sql` 다시 Run |
| 앱이 "… 는 있는데 … 가 없어요" 로 멈춤 | Secrets 에 `SUPABASE_URL`·`SUPABASE_KEY` 를 둘 다 넣기 (로그인 없는 공용 로컬 모드로 열리지 않게 일부러 멈춤) |
| 앱이 "Streamlit Secrets 설정을 읽지 못했어요 (형식 오류, line n)" 로 멈춤 | Secrets 의 n번째 줄 형식 확인: `NAME = "값"` (값은 큰따옴표) |
| Logs 에 "예전 anon public 키" 경고 | 1-4 의 순서대로 publishable 키로 교체 (예전 키는 2026년 말까지 폐지 예정) |
| 예전 키를 끈 뒤 모두 로그인이 안 됨 | Secrets 에 아직 anon 키가 있음 → publishable 키로 바꾸거나, 예전 키를 잠시 다시 켬 |
| 가입 후 "인증 링크를 확인해 주세요" 만 나오고 메일이 안 옴 | Supabase 의 Confirm email 이 켜져 있음 → 1-3 참고 |
| 갑자기 모두 로그인이 안 됨 | Supabase 프로젝트가 일시 정지됐는지 대시보드에서 확인 후 Restore |
| 내 옷장에 '한번 입어보기' 탭이 안 보임 | Secrets 에 `TRYON_SPACE_URL` 이 있는지 (탭에서 고를 수 있는 옷은 상의·하의·원피스·아우터, 신발 미지원) |
| 가상 착용 창에 "허용하지 않은 주소" | Space 변수 `ALLOWED_GARMENT_HOSTS` 가 내 Supabase 호스트와 같은지 |
| 앱 안 창에서 카메라가 안 켜짐 | 브라우저가 겹친 창의 카메라를 막을 수 있음 → "새 창에서 열기" 또는 사진 올리기 사용 |
| 새 커밋을 올린 뒤 로그인하면 `ImportError` (예: `cannot import name … from 'screens.common'`) | 서버가 프로세스를 다시 시작하지 않아 옛 모듈이 남은 것. 2026-12-20부터 `app.py`가 스스로 다시 불러오지만, 그래도 나오면 Streamlit Community Cloud → 앱 → **⋮ → Reboot app** |
| 화면 개편 뒤 문제가 생겨 예전 화면이 필요함 | Secrets 에 `UI_VERSION = "old"` (3-1) |
| 앱 설치가 PyTorch 에서 실패 | Advanced settings 의 Python 이 3.11~3.13 인지 (3.12 권장) |
