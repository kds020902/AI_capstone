"""분류기 학습 파이프라인(train_classifier)과 평가·보정 집계(eval_calibration) 단위 시험."""
import pytest
from PIL import Image

from scripts.eval_calibration import summarize_logits
from scripts.train_classifier import (
    class_weights,
    compute_ece,
    extract_features,
    fit_temperature,
    set_frozen_eval,
)


def test_class_weights_balances_imbalance():
    pytest.importorskip("torch")
    w = class_weights([0] * 100 + [1] * 25 + [2] * 4, 3)
    assert w[2] > w[1] > w[0]
    assert pytest.approx(float(w.mean()), rel=1e-5) == 1.0
    assert pytest.approx(float(w[2] / w[0]), rel=1e-4) == 5.0


def test_set_frozen_eval_protects_frozen_batchnorm():
    torch = pytest.importorskip("torch")
    from torchvision import models

    model = models.efficientnet_b0(weights=None)
    model.train()
    set_frozen_eval(model, n_free=2)
    split = len(model.features) - 2
    for i in range(split):
        assert not model.features[i].training
        for m in model.features[i].modules():
            if isinstance(m, torch.nn.BatchNorm2d):
                assert not m.training
    for i in range(split, len(model.features)):
        assert model.features[i].training


def test_temperature_scaling_reduces_nll_and_ece_on_overconfident_logits():
    torch = pytest.importorskip("torch")
    # 과신된 로짓: 정답 60%인데 로짓 스케일이 커서 softmax가 거의 0.99
    logits = torch.tensor([
        [6.0, 0.0, 0.0],
        [5.5, 0.0, 0.0],
        [5.0, 0.0, 0.0],
        [0.0, 5.0, 0.0],
        [0.0, 0.0, 5.5],
        [4.5, 0.0, 0.0],
        [5.0, 0.0, 0.0],
        [0.0, 4.5, 0.0],
        [5.0, 0.0, 0.0],
        [4.5, 0.0, 0.0],
    ])
    targets = torch.tensor([0, 0, 0, 1, 2, 0, 1, 2, 2, 1])  # 6/10 정답
    raw_nll = float(torch.nn.functional.cross_entropy(logits, targets))
    raw_ece = compute_ece(torch.softmax(logits, dim=1), targets)

    t = fit_temperature(logits, targets)
    cal_nll = float(torch.nn.functional.cross_entropy(logits / t, targets))
    cal_ece = compute_ece(torch.softmax(logits / t, dim=1), targets)

    assert t > 1.5
    assert cal_nll < raw_nll
    assert cal_ece < raw_ece


def test_extract_features_invalidates_cache_when_file_changes(tmp_path):
    torch = pytest.importorskip("torch")
    from torchvision import datasets, transforms

    cls_dir = tmp_path / "data" / "청바지"
    cls_dir.mkdir(parents=True)
    img_path = cls_dir / "a.jpg"
    Image.new("RGB", (32, 32), (10, 20, 30)).save(img_path, quality=90)

    ds = datasets.ImageFolder(tmp_path / "data", transform=transforms.ToTensor())
    calls = {"n": 0}

    def encode(x):
        calls["n"] += 1
        return x.mean(dim=(2, 3))

    cache = tmp_path / "cache.pt"
    x1, _ = extract_features(encode, ds, batch_size=4, flip=False, cache_path=cache, meta={"k": 1})
    assert calls["n"] == 1

    # 동일 상태에서는 캐시 적중
    x2, _ = extract_features(encode, ds, batch_size=4, flip=False, cache_path=cache, meta={"k": 1})
    assert calls["n"] == 1 and torch.allclose(x1, x2)

    # 파일 내용이 바뀌면 캐시 무효화
    Image.new("RGB", (64, 64), (200, 150, 100)).save(img_path, quality=95)
    x3, _ = extract_features(encode, ds, batch_size=4, flip=False, cache_path=cache, meta={"k": 1})
    assert calls["n"] == 2 and not torch.allclose(x1, x3)

    # 메타 설정이 바뀌어도 캐시 무효화
    extract_features(encode, ds, batch_size=4, flip=False, cache_path=cache, meta={"k": 2})
    assert calls["n"] == 3


def test_summarize_logits_reports_accuracy_and_high_conf_errors():
    pytest.importorskip("torch")
    classes = ["청바지", "슬랙스", "반팔 티셔츠"]
    # 0번: 청바지 정답 + 고확신, 1번: 슬랙스 오답(청바지 고확신, 대분류 하의는 일치), 2번: 반팔 정답 + 저확신
    logits = [
        [6.0, 0.0, 0.0],
        [5.0, 0.0, 0.0],
        [0.4, 0.3, 0.6],
    ]
    targets = [0, 1, 2]
    s = summarize_logits(logits, targets, classes, temperature=1.0)
    assert s["n"] == 3
    assert s["top1_correct"] == 2
    assert s["top3_correct"] == 3
    assert s["main_correct"] == 3
    assert s["sure_count"] == 2
    assert s["high_conf_errors"] == 1
    assert s["sure_acc"] == 0.5
