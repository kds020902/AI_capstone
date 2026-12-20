"""옷장 중심 화면: 옷 그림, 코디 보드 계산(core/board.py), 코디 보드·저장 코디 화면 흐름, 옛 화면으로 되돌리기."""
import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from core import board, db
from core.garment_art import DRAW, color_bar_svg, fill_of, garment_svg
from core.recommender import recommend
from core.taxonomy import SUBCATEGORIES, rule_for
from tests.helpers import starter_items

ROOT = Path(__file__).resolve().parents[1]
APP = str(ROOT / "app.py")
TIMEOUT = 120


def _w(apparent, rain=False):
    return {"temperature": apparent, "apparent": apparent, "rain": rain}


def _by(items, name):
    return next(x for x in items if x["name"] == name)


# ---------------------------------------------------------------- 옷 그림
def test_every_subcategory_has_its_own_picture():
    """분류표의 모든 종류에 그림이 있고, 올바른 SVG 이며, 옷 색이 그림에 들어간다."""
    assert set(SUBCATEGORIES) <= set(DRAW)
    seen = set()
    for sub in SUBCATEGORIES:
        svg = garment_svg({"subcategory": sub, "category": rule_for(sub)["main_category"], "color": "navy"})
        ET.fromstring(svg)
        assert fill_of("navy") in svg
        seen.add(svg)
    assert len(seen) == len(SUBCATEGORIES)          # 종류마다 다른 그림


def test_picture_color_and_fallbacks():
    assert fill_of("#A1B2C3") == "#a1b2c3" and fill_of("네이비") == fill_of("navy") and fill_of(None) == fill_of("모르는색")
    old = garment_svg({"subcategory": "야상/필드재킷", "category": "아우터", "color": "khaki"})     # 옛 이름
    assert old == garment_svg({"subcategory": "야상·필드재킷", "category": "아우터", "color": "khaki"})
    for item in ({"subcategory": "없는 종류", "category": "하의"}, {"subcategory": None, "category": "신발"}, {}):
        ET.fromstring(garment_svg(item))
    bar = color_bar_svg([("black", 3), ("", 1)])
    assert len(ET.fromstring(bar)) == 2 and ET.fromstring(color_bar_svg([])) is not None


# ---------------------------------------------------------------- 코디 보드 계산
def test_all_results_keeps_rule_order_and_default_is_unchanged():
    items = starter_items("male")
    top = recommend(items, 11, 11, 70, 0, False, 8, "등교", 0, 0, 3)
    ranked = recommend(items, 11, 11, 70, 0, False, 8, "등교", 0, 0, 3, all_results=True)
    assert len(top["results"]) == 3 and len(ranked["results"]) == ranked["n_combos"] > 3
    assert ranked["results"][0]["pieces"] == top["results"][0]["pieces"]
    scores = [r["score"] for r in ranked["results"]]
    assert max(scores) == scores[0]


def test_board_score_equals_recommendation_score():
    """직접 올린 코디의 점수는 같은 옷으로 받은 추천의 점수와 같다 (점수를 따로 만들지 않는다)."""
    items = starter_items("male")
    for r in recommend(items, 11, 11, 70, 0, False, 8, "등교", 0, 0, 3)["results"]:
        out = board.evaluate(r["pieces"], _w(11), "등교", 0, 0)
        assert out["ok"] and out["result"]["score"] == r["score"]


def test_fill_keeps_chosen_items_and_matches_must_include():
    items = starter_items("male")
    hood = _by(items, "네이비 후드티")
    out = board.complete(items, [hood], _w(11), "등교", 0, 0)
    cats = [p["category"] for p in out["result"]["pieces"]]
    assert out["ok"] and hood in out["result"]["pieces"] and {"상의", "하의", "신발"} <= set(cats) and cats.count("상의") == 1
    best = recommend(items, 11, 11, 70, 0, False, 8, "등교", 0, 0, 1, must_include=hood["id"])["results"][0]
    assert out["result"]["score"] == best["score"]
    two = board.complete(items, [_by(items, "화이트 셔츠"), _by(items, "블랙 슬랙스")], _w(18), "격식", 0, 0)
    assert two["ok"] and {"화이트 셔츠", "블랙 슬랙스"} <= {p["name"] for p in two["result"]["pieces"]}
    assert board.complete(items, [], _w(11), "등교", 0, 0)["ok"]                 # 아무것도 안 골라도 채운다


def test_board_explains_why_a_choice_does_not_work():
    items = starter_items("male")
    shoes = board.complete(items, [_by(items, "블랙 구두")], _w(11), "운동", 0, 0)
    assert not shoes["ok"] and "'운동'에는 추천하지 않는" in shoes["why"][0]
    pair = board.complete(items, [_by(items, "네이비 캐주얼 블레이저"), _by(items, "그레이 러닝화")], _w(15), "등교", 0, 0)
    assert not pair["ok"] and "어색한 조합" in " ".join(pair["why"])
    hot = board.complete(items, [_by(items, "블랙 숏패딩")], _w(30), "등교", 0, 0)
    assert not hot["ok"] and "30℃에는 맞지 않는" in hot["why"][0]


def test_board_notes_are_about_chosen_items_not_the_wardrobe():
    items = starter_items("male")
    look = [_by(items, n) for n in ("네이비 후드티", "중청 스트레이트 청바지", "화이트 스니커즈")]
    assert board.evaluate(look[:1], _w(11), "등교", 0, 0) == {"ok": False, "incomplete": True}
    cold = board.evaluate(look, _w(5), "등교", 0, 0)
    assert cold["ok"] and any("겉옷 칸" in w for w in cold["warnings"]) and not any("옷장에" in w for w in cold["warnings"])
    thin = board.evaluate(look + [_by(items, "그레이 후드집업")], _w(0), "등교", 0, 0)
    assert thin["ok"] and any("두꺼운 겉옷" in w for w in thin["warnings"])
    shorts = board.complete(items, [_by(items, "네이비 반바지")], _w(8), "등교", 0, 0)
    assert shorts["ok"] and any("반바지" in w and "맞지 않는" in w for w in shorts["warnings"])


def test_dress_takes_the_top_slot_and_no_bottom():
    items = starter_items("female")
    dress = _by(items, "베이지 셔츠원피스")
    out = board.complete(items, [dress], _w(24), "데이트", 0, 0)
    assert out["ok"] and not any(p["category"] in ("상의", "하의") for p in out["result"]["pieces"])
    placed = board.board_pieces(out["result"]["pieces"])
    assert placed["상의"] is dress and "하의" not in placed and board.slot_of(dress) == "상의"
    assert dress in board.slot_items(items, "상의") and dress not in board.slot_items(items, "하의")


def test_layered_inner_is_not_put_on_the_board():
    inner = {"id": 1, "name": "흰 반팔", "category": "상의", "subcategory": "반팔 티셔츠"}
    over = {"id": 2, "name": "셔츠", "category": "상의", "subcategory": "셔츠"}
    assert board.board_pieces([inner, over])["상의"] is over


def test_worn_counts_and_closet_summary():
    rows = [{"worn_at": "2026-12-05T09:00:00", "pieces_json": json.dumps([{"id": 1}, {"id": 2}])},
            {"worn_at": "2026-12-01T09:00:00", "pieces_json": json.dumps([{"id": 2}])}]
    assert board.worn_counts(rows) == {1: (1, "2026-12-05"), 2: (2, "2026-12-05")}
    s = board.closet_summary(starter_items("male"))
    assert s["total"] == 30 and dict(s["categories"]) == {"상의": 10, "하의": 6, "아우터": 8, "신발": 6}
    assert s["colors"][0] == ("black", 9) and sum(n for _, n in s["colors"]) == 30


# ---------------------------------------------------------------- 화면 흐름
pytest.importorskip("streamlit.testing.v1")
from streamlit.testing.v1 import AppTest  # noqa: E402


def _button(at, label):
    return next(b for b in at.button if b.label == label)


def _goto(at, page):
    at.sidebar.radio[0].set_value(page).run()


def _start(tmp_path, monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    monkeypatch.setenv("UI_VERSION", "new")
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "board.sqlite3")
    return AppTest.from_file(APP, default_timeout=TIMEOUT).run()


def test_closet_is_first_screen_and_board_flow(tmp_path, monkeypatch):
    at = _start(tmp_path, monkeypatch)
    assert not at.exception and at.sidebar.radio[0].options[:2] == ["내 옷장", "코디 보드"]
    assert at.sidebar.radio[0].value == "프로필"                       # 프로필이 없으면 프로필부터
    next(t for t in at.text_input if t.label == "이름 / 닉네임").input("보드")
    _button(at, "사용자 생성").click().run()
    uid = db.list_users()[0]["id"]
    db.add_starter_wardrobe(uid)
    items = {x["name"]: x["id"] for x in db.list_wardrobe_items(uid)}
    hood = items["네이비 후드티"]

    _goto(at, "내 옷장")
    assert [m.label for m in at.metric][:2] == ["입는 옷", "상의"] and at.metric[0].value == "30벌"
    next(t for t in at.text_input if t.label == "이름/세부분류 검색").input("후드티").run()
    at.button(key=f"use_{hood}").click().run()                         # 이 옷으로 코디 → 보드로 가서 나머지를 채움
    assert not at.exception and at.sidebar.radio[0].value == "코디 보드"
    assert at.selectbox(key="board_상의").value == hood
    assert at.selectbox(key="board_하의").value and at.selectbox(key="board_신발").value
    assert any("코디 점수" in m.value for m in at.markdown) and at.button(key="board_fill").disabled

    at.button(key="board_save").click().run()
    assert any("코디를 저장했습니다" in s.value for s in at.success)
    at.button(key="board_save").click().run()                          # 다시 눌러도 한 번만
    saved = db.list_saved_outfits(uid)
    assert len(saved) == 1 and saved[0]["weather_source"] == "board" and db.count_recommendation_sessions(uid) == 1
    at.button(key="board_worn").click().run()
    worn = db.list_worn_outfits(uid)
    assert len(worn) == 1 and worn[0]["recommendation_id"] == saved[0]["recommendation_id"]
    assert hood in [p["id"] for p in json.loads(worn[0]["pieces_json"])]

    at.selectbox(key="board_purpose").set_value("운동").run()            # 목적에 안 맞는 신발: 이유를 알리고 저장을 막음
    at.selectbox(key="board_신발").set_value(items["블랙 구두"]).run()
    assert any("추천하지 않는" in w.value for w in at.warning) and at.button(key="board_save").disabled
    at.button(key="board_clear").click().run()
    assert all(at.selectbox(key=f"board_{s}").value is None for s in board.SLOTS)
    at.button(key="board_fill").click().run()                          # 빈 보드에서 채우기
    assert not at.exception and at.selectbox(key="board_상의").value and any("코디 점수" in m.value for m in at.markdown)

    _goto(at, "저장 코디")
    assert not at.exception and any("직접 조합" in m.value for m in at.markdown)
    assert any("자주 입은 옷" in m.value for m in at.markdown)
    at.button(key=f"saved_open_{saved[0]['recommendation_id']}").click().run()
    assert at.sidebar.radio[0].value == "코디 보드" and at.selectbox(key="board_상의").value == hood
    assert not at.exception


def test_board_and_saved_without_items_say_what_to_do(tmp_path, monkeypatch):
    at = _start(tmp_path, monkeypatch)
    next(t for t in at.text_input if t.label == "이름 / 닉네임").input("빈옷장")
    _button(at, "사용자 생성").click().run()
    _goto(at, "코디 보드")
    assert not at.exception and any("옷장에 입는 옷이 없어요" in i.value for i in at.info)
    _goto(at, "저장 코디")
    assert not at.exception and any("저장된 코디가 없습니다" in i.value for i in at.info)
    _goto(at, "내 옷장")
    assert not at.exception and any("아직 옷이 없어요" in i.value for i in at.info)


def test_default_screens_are_original(tmp_path):
    """설정 없이 개편 전 화면(메뉴·옷장 카드)이 그대로 열린다. 화면 묶음이 바뀌므로 새 프로세스에서 본다."""
    code = f"""
import json, sys
sys.path.insert(0, {str(ROOT)!r})
from core import db
db.DB_PATH = __import__("pathlib").Path({str(tmp_path / "old.sqlite3")!r})
db.init_db()
uid = db.create_user("옛화면", "male", 0, 0)
db.add_starter_wardrobe(uid)
from streamlit.testing.v1 import AppTest
at = AppTest.from_file({APP!r}, default_timeout={TIMEOUT}).run()
pages = list(at.sidebar.radio[0].options)
at.sidebar.radio[0].set_value("내 옷장").run()
labels = sorted({{b.label for b in at.button}})
print(json.dumps({{"pages": pages, "labels": labels, "error": bool(at.exception)}}, ensure_ascii=True))
"""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    env.pop("UI_VERSION", None)
    env.pop("SUPABASE_URL", None), env.pop("SUPABASE_KEY", None)
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=str(tmp_path), timeout=300)
    assert out.returncode == 0, out.stderr[-2000:]
    got = json.loads(out.stdout.strip().splitlines()[-1])
    assert not got["error"]
    assert got["pages"][:6] == ["홈", "프로필", "내 옷장", "오늘의 추천", "사기 전에 맞춰보기", "저장 코디"]
    assert "정보 수정" in got["labels"] and "이 옷으로 코디" not in got["labels"]


def test_running_server_picks_up_new_code_and_screen_switch(tmp_path):
    """배포 서버처럼 프로세스는 그대로 두고 파일·설정만 바꿔도 새 코드로 돈다 (2026-12-20 배포에서 로그인 뒤 ImportError).
    ① 소스 파일이 바뀌면 다시 불러옴 ② 옛 모듈이 남아 import 가 어긋나면 비우고 다시 불러옴 ③ UI_VERSION 을 실행 중에 바꿔도 화면이 바뀜."""
    import shutil
    site = tmp_path / "site"
    for name in ("app.py", "core", "screens", "assets", "data", "OLD_COSET/streamlit"):
        src, dst = ROOT / name, site / name
        if src.is_dir():
            shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.sqlite3", "uploads"))
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
    code = f"""
import json, os, sys
site = __import__("pathlib").Path({str(site)!r})
sys.path.insert(0, str(site))
from streamlit.testing.v1 import AppTest
def run():
    at = AppTest.from_file(str(site / "app.py"), default_timeout={TIMEOUT}).run()
    return [str(e.value)[:200] for e in at.exception], (list(at.sidebar.radio[0].options) if at.sidebar.radio else [])
os.environ["UI_VERSION"] = "new"
out = {{"first": run()}}
# ① 소스가 바뀜: 새 화면 파일이 공통 모듈의 새 이름을 쓴다 (다시 불러오지 않으면 옛 모듈에 그 이름이 없음)
with open(site / "screens" / "common.py", "a", encoding="utf-8") as f:
    f.write("\\nNEW_AFTER_DEPLOY = '바뀐 코드'\\n")
with open(site / "screens" / "board.py", "a", encoding="utf-8") as f:
    f.write("\\nfrom screens.common import NEW_AFTER_DEPLOY  # noqa: E402\\n")
out["changed"] = run()
out["reloaded"] = getattr(sys.modules["screens.board"], "NEW_AFTER_DEPLOY", None)
# ② 기록 없이 옛 모듈만 남은 프로세스 (이 수정 전의 app.py 로 돌던 서버가 새 app.py 를 받은 순간)
del sys._fit_source_stamp
del sys.modules["screens.common"].BOARD_PENDING
del sys.modules["screens.board"]
out["stale"] = run()
# ③ 실행 중에 옛 화면으로, 다시 새 화면으로
os.environ["UI_VERSION"] = "old"
out["old"] = run()
del os.environ["UI_VERSION"]
out["default"] = run()
os.environ["UI_VERSION"] = "new"
out["new"] = run()
print(json.dumps(out, ensure_ascii=True))
"""
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    for name in ("SUPABASE_URL", "SUPABASE_KEY", "UI_VERSION"):
        env.pop(name, None)
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, env=env, cwd=str(tmp_path), timeout=300)
    assert done.returncode == 0, done.stderr[-2000:]
    got = json.loads(done.stdout.strip().splitlines()[-1])
    for step in ("first", "changed", "stale", "old", "new"):
        assert got[step][0] == [], (step, got[step][0])
    assert got["reloaded"] == "바뀐 코드"
    assert "코디 보드" in got["first"][1] and "코디 보드" in got["stale"][1] and "코디 보드" in got["new"][1]
    assert got["default"] == got["old"]
    assert got["old"][1][0] == "홈" and "코디 보드" not in got["old"][1]


def test_old_screens_are_the_ones_from_before_the_change():
    """보관한 옛 화면 묶음에는 새 화면 파일이 없고, 옛 화면이 쓰는 저장소 함수는 지금도 있다."""
    old = ROOT / "OLD_COSET" / "streamlit" / "screens"
    names = sorted(p.name for p in old.glob("*.py"))
    assert "board.py" not in names and {"wardrobe.py", "home.py", "saved.py", "common.py", "context.py"} <= set(names)
    assert (ROOT / "OLD_COSET" / "streamlit" / "assets" / "fit_logo.png").exists()
    import re
    used = set()
    for p in old.glob("*.py"):
        used |= set(re.findall(r"app\.store\.(\w+)\(", p.read_text(encoding="utf-8")))
    assert used and all(hasattr(db, name) for name in used), sorted(n for n in used if not hasattr(db, n))
