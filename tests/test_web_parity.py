"""웹 체험판(자바스크립트)이 앱(파이썬)과 같은 결과를 내는지. node가 없으면 건너뛴다.

- 추천: 같은 옷장·조건에서 '모든 후보 코디의 점수'와 경고 문구, 저녁 대비 겉옷 안내가 같아야 한다
- 분류기: web/model 의 가중치(float16)로 계산한 로짓이 PyTorch 체크포인트와 거의 같아야 한다
"""
import itertools
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from core import recommender as R
from core.shopping import candidate_report
from core.taxonomy import RULES, current_season, item_seasons, season_label
from scripts.build_web import closet_data
from tests.helpers import THERMAL, starter_items

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node가 없어 웹 체험판 비교를 건너뜀")


def _key(r):
    return ",".join(str(i) for i in sorted(p["id"] for p in r["pieces"]))


def _entries(results):
    """순위 순서 그대로: 옷 id = 점수 | 챙길 겉옷 | 이유 문구 전부."""
    return [_key(r) + "=" + f"{r['score']:.4f}" + "|" + (str(r["carry"]["id"]) if r.get("carry") else "")
            + "|" + " / ".join(r["reasons"]) for r in results]


def test_js_recommender_matches_python(monkeypatch, tmp_path):
    """같은 조건에서 모든 후보 코디의 순위·점수·이유·경고와 TOP 3(다양화 후)가 같아야 한다."""
    real_pick = R._pick_diverse
    cases, expected = [], []
    for gender, purpose, t, rain, thermal, drop in itertools.product(
            ["male", "female"], ["등교", "데이트", "운동", "격식"], [-5, 5, 15, 25, 33], [False, True],
            ["보통", "추위를 잘 탐", "더위를 잘 탐"], [None, 12]):
        cold, heat = THERMAL[thermal]
        items = starter_items(gender)
        later = None if drop is None else {"temperature": t - drop, "apparent_temperature": t - drop, "label": "21시"}
        top = [_key(r) for r in R.recommend(items, t, t, 60, 0, rain, 8, purpose, cold, heat, 3, later=later)["results"]]
        monkeypatch.setattr(R, "_pick_diverse", lambda scored, k: scored)  # 다양화 전 전체 후보로 비교
        out = R.recommend(items, t, t, 60, 0, rain, 8, purpose, cold, heat, 3, later=later)
        monkeypatch.setattr(R, "_pick_diverse", real_pick)
        ctx = out["context"]
        expected.append({"entries": _entries(out["results"]), "temps": [ctx["t_env"], ctx["t_filter"], ctx["t_pref"]],
                         "top": top, "warnings": out["warnings"]})
        args = {"temperature": t, "apparent": t, "rain": rain, "purpose": purpose, "cold": cold, "heat": heat}
        if later:
            args["later"] = {"temperature": t - drop, "apparent": t - drop, "label": "21시"}
        cases.append({"items": items, "args": args})
    src = tmp_path / "cases.json"
    src.write_text(json.dumps({"data": closet_data(), "cases": cases}, ensure_ascii=False), encoding="utf-8")
    got = json.loads(subprocess.run([NODE, str(ROOT / "tests/js/recommend.js"), str(src)],
                                    capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    for case, exp, js in zip(cases, expected, got):
        assert js["entries"] == exp["entries"], case["args"]
        assert js["top"] == exp["top"], case["args"]
        assert js["temps"] == exp["temps"] and js["warnings"] == exp["warnings"], case["args"]


def test_js_eligibility_matches_python(tmp_path):
    """모든 종류 × 기온 × 목적 × 비 × 사용자 체크에서 후보 자격·젖음 부담·온도 계산이 같아야 한다."""
    from core.eligibility import item_flags, temperature_context, wet_burden
    items = [{"subcategory": sub, "rain_ok": ok} for sub in list(RULES) + ["없는 종류"] for ok in (0, 1)]
    conds = [(t, rain, purpose, cold, heat) for t in range(-10, 41, 3) for rain in (False, True)
             for purpose in ("등교", "데이트", "운동", "격식") for cold, heat in THERMAL.values()]
    exp = {"flags": [], "wet": [wet_burden(x) for x in items], "temps": []}
    for t, rain, purpose, cold, heat in conds:
        ctx = temperature_context(t, t + 0.5, rain, purpose, cold, heat)
        exp["temps"].append([ctx["t_env"], ctx["t_filter"], ctx["t_pref"]])
        exp["flags"].append([None if (f := item_flags(x, ctx)) is None else list(f) for x in items])
    src = tmp_path / "elig.json"
    src.write_text(json.dumps({"data": closet_data(), "items": items, "conds": conds}, ensure_ascii=False), encoding="utf-8")
    got = json.loads(subprocess.run([NODE, str(ROOT / "tests/js/eligibility.js"), str(src)],
                                    capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got["wet"] == exp["wet"]
    assert got["temps"] == exp["temps"]
    assert got["flags"] == exp["flags"]


def test_js_seasons_match_python(tmp_path):
    items = [{"subcategory": sub, "seasons": None} for sub in RULES]
    items += [{"subcategory": "반팔 티셔츠", "seasons": "봄·가을|여름"}, {"subcategory": "패딩", "seasons": "겨울|모름"},
              {"subcategory": "없는 종류", "seasons": ""}]
    src = tmp_path / "items.json"
    src.write_text(json.dumps({"data": closet_data(), "items": items}, ensure_ascii=False), encoding="utf-8")
    got = json.loads(subprocess.run([NODE, str(ROOT / "tests/js/seasons.js"), str(src)],
                                    capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    for item, js in zip(items, got["items"]):
        assert js["seasons"] == item_seasons(item) and js["label"] == season_label(item_seasons(item)), item
    assert got["months"] == [current_season(m) for m in range(1, 13)]


def test_js_shopping_report_matches_python(tmp_path):
    def cand(name, cat, sub, color, warmth):
        return {"name": name, "category": cat, "subcategory": sub, "color": color, "warmth": warmth, "rain_ok": 0}
    keep = ("반팔 티셔츠", "반바지", "청바지", "슬랙스", "셔츠", "스니커즈", "로퍼", "블레이저", "가디건")
    summer = [x for x in starter_items("male") if x["subcategory"] in keep]
    cases = [(cand("베이지 트렌치코트", "아우터", "코트", "beige", 3), starter_items("male")),     # fit
             (cand("흰 반팔", "상의", "반팔 티셔츠", "white", 1), starter_items("male")),          # dup
             (cand("그레이 니트", "상의", "니트", "gray", 3), summer),                             # gap
             (cand("실버 힐", "신발", "힐", "gray", 1), starter_items("female")),
             (cand("레드 니트", "상의", "니트", "red", 3), [x for x in starter_items("female") if x["category"] != "신발"]),
             (cand("블랙 원피스", "원피스", "원피스", "black", 2), starter_items("female")),
             (cand("연청 청바지", "하의", "청바지", "skyblue", 2), starter_items("female")),
             (cand("카멜 코트", "아우터", "코트", "camel", 4), starter_items("female"))]   # 원피스 + 후보 겉옷 조합
    src = tmp_path / "shop.json"
    src.write_text(json.dumps({"data": closet_data(), "cases": [{"cand": c, "items": i} for c, i in cases]},
                              ensure_ascii=False), encoding="utf-8")
    got = json.loads(subprocess.run([NODE, str(ROOT / "tests/js/shopping.js"), str(src)],
                                    capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    for (c, items), js in zip(cases, got):
        r = candidate_report(c, items)
        assert js["verdict"] == list(r["verdict"]) and js["total"] == r["total"], c["name"]
        assert js["partners"] == r["partners"] and js["seasons"] == r["seasons"], c["name"]
        assert js["improves"] == [[x["season"], x["purpose"], x["before"], x["after"]] for x in r["improves"]], c["name"]
        assert js["same_type"] == [x["name"] for x in r["similar"]["same_type"]], c["name"]
        assert js["same_color"] == [x["name"] for x in r["similar"]["same_color"]], c["name"]
        for (season, purpose), cell in r["cells"].items():
            n, best, without, temp, scores = js["cells"][f"{season}|{purpose}"]
            assert (n, best, without, temp) == (cell["n"], cell["best"], cell["best_without"], cell["temp"]), (c["name"], season, purpose)
            assert scores == [x["score"] for x in cell["results"]], (c["name"], season, purpose)


def test_js_classifier_matches_pytorch(tmp_path):
    torch = pytest.importorskip("torch")
    pytest.importorskip("torchvision")
    from PIL import Image, ImageDraw
    from torchvision import models, transforms

    ck = torch.load(ROOT / "models/clothing_classifier.pt", map_location="cpu")
    m = models.efficientnet_b0(weights=None)
    m.classifier[1] = torch.nn.Linear(m.classifier[1].in_features, len(ck["classes"]))
    m.load_state_dict(ck["state_dict"])
    m.eval()
    tf = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(),
                             transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])])
    images = []
    for bg, fg, box in [((245, 245, 245), (30, 40, 80), (60, 30, 160, 200)), ((150, 120, 90), (200, 60, 60), (40, 70, 190, 160))]:
        img = Image.new("RGB", (224, 224), bg)
        ImageDraw.Draw(img).rectangle(box, fill=fg)
        images.append(tf(img))
    x = torch.stack(images)
    with torch.no_grad():
        ref = m(x)
    src = tmp_path / "x.f32"
    x.numpy().astype("<f4").tofile(src)
    got = json.loads(subprocess.run([NODE, str(ROOT / "tests/js/classify.js"), str(src), str(len(images))],
                                    capture_output=True, text=True, encoding="utf-8", check=True).stdout)
    assert got["classes"] == list(ck["classes"]), "web/model 이 models/clothing_classifier.pt 와 다른 모델입니다 (build_web.py 다시 실행)"
    js = torch.tensor(got["logits"])
    assert (js - ref).abs().max() < 0.25  # float16 가중치라 약간의 차이는 있음
    assert torch.equal(js.argmax(1), ref.argmax(1))


def test_web_thermal_types_come_from_python():
    """웹 체험판의 체감 성향 5단계가 앱(core/eligibility.py)과 같은 표에서 온다."""
    from core.eligibility import THERMAL_TYPES
    web = (ROOT / "web" / "src" / "app_body.html").read_text(encoding="utf-8")
    assert "const THERMAL = DATA.THERMAL_TYPES;" in web
    assert closet_data()["THERMAL_TYPES"] == [[k, c, h] for k, (c, h) in THERMAL_TYPES.items()]
