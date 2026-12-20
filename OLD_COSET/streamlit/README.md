# 옛 화면 묶음 (Streamlit, 2026-12-20 개편 전)

옷장 중심으로 화면을 바꾸기 전의 `screens/` 와 `assets/` 를 그대로 둔 것입니다 (커밋 `49318e7` 기준, 파일 내용 변경 없음).

- 쓰는 법: 설정 `UI_VERSION=old` (Streamlit Secrets 또는 환경 변수). `app.py` 가 이 폴더의 `screens` 를 불러옵니다. 자세한 순서는 `DEPLOY.md` 3-1.
- 저장소(`core/db.py`·`core/cloud_store.py`)와 추천 규칙(`core/`)은 새 화면과 같이 씁니다. 옛 화면이 쓰는 저장소 함수가 사라지지 않았는지는 `tests/test_closet_board.py` 가 확인합니다.
- 이 폴더의 파일은 고치지 않습니다. 화면을 고칠 때는 최상위 `screens/` 를 고칩니다.
