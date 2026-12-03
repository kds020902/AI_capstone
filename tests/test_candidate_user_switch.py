"""로컬 사용자 전환 중 구매 후보 저장 재시도와 사진 소유권."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from core import db
from core.media import LocalMedia
from screens import shopping
from tests.test_app_flow import APP, TIMEOUT, _button, _goto, _photo


@pytest.mark.parametrize("with_photo", [False, True])
def test_candidate_retry_survives_user_switch(tmp_path, monkeypatch, with_photo):
    """A 저장 응답 유실 → B 저장 → A 재시도: 각자 한 후보·자기 사진만 유지한다."""
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "app.sqlite3")
    monkeypatch.setattr(LocalMedia, "__init__", lambda self, folder: setattr(self, "folder", tmp_path))
    monkeypatch.setattr(shopping, "classify_clothing_image", lambda image: {"ok": False, "message": "수동 확인"})
    db.init_db()
    a = db.create_user("A", "male", 0, 0)
    b = db.create_user("B", "male", 0, 0)
    create = db.create_candidate
    lost = [False]

    def lose_first_response(user_id, *args, **kwargs):
        result = create(user_id, *args, **kwargs)
        if user_id == a and not lost[0]:
            lost[0] = True
            raise ConnectionError("response lost")
        return result

    monkeypatch.setattr(db, "create_candidate", lose_first_response)
    at = AppTest.from_file(APP, default_timeout=TIMEOUT).run()
    _goto(at, "사기 전에 맞춰보기")
    if with_photo:
        at.file_uploader[0].set_value(_photo(3)).run()
    _button(at, "구매 후보로 저장").click().run()
    assert at.error and len(db.list_candidates(a)) == 1
    request_a = at.session_state["cand_request"]
    path_a = db.list_candidates(a)[0]["image_path"]

    at.sidebar.selectbox[0].select(f"B · 남성 (ID {b})").run()
    assert not at.exception
    assert at.session_state["cand_request"] is None
    assert at.session_state["cand_photo"] is None
    _button(at, "구매 후보로 저장").click().run()
    assert not at.exception and len(db.list_candidates(b)) == 1
    path_b = db.list_candidates(b)[0]["image_path"]
    if with_photo:
        assert path_a != path_b
        assert Path(path_b).name.startswith(f"cand_{b}_")

    at.sidebar.selectbox[0].select(f"A · 남성 (ID {a})").run()
    assert at.session_state["cand_request"] == request_a
    _button(at, "구매 후보로 저장").click().run()
    assert not at.exception
    assert len(db.list_candidates(a)) == len(db.list_candidates(b)) == 1
    assert db.list_candidates(a)[0]["image_path"] == path_a
    assert at.session_state["cand_request"] is None
    if with_photo:
        assert len(list(tmp_path.glob("cand_*.jpg"))) == 2
