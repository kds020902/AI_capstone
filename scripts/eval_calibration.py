"""분류기 홀드아웃 평가·확신도 보정(ECE / Temperature Scaling)·전처리/TTA 비교 스크립트.

사용 예:
  python scripts/eval_calibration.py --images-dir /path/to/grigorev_192 --mode orig
  python scripts/eval_calibration.py --images-dir /path/to/grigorev_192 --mode all --out docs/eval/holdout_report.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.media import open_upright  # noqa: E402
from core.taxonomy import SUBCATEGORY_TO_MAIN, canonical_subcategory  # noqa: E402
from core.vision import SURE_CONFIDENCE  # noqa: E402
from scripts.train_classifier import compute_ece, fit_temperature  # noqa: E402

DEFAULT_CHECKPOINT = ROOT / "models" / "clothing_classifier.pt"
DEFAULT_CSV = ROOT / "data" / "grigorev_relabel.csv"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_holdout_rows(csv_path: Path = DEFAULT_CSV, split: str = "test"):
    rows = []
    with open(csv_path, encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if (r.get("split") or "").strip() == split:
                rows.append((r["image"].strip(), canonical_subcategory(r["label"].strip())))
    return rows


def _reencode_q92(im: Image.Image) -> Image.Image:
    buf = io.BytesIO()
    im.save(buf, "JPEG", quality=92)
    buf.seek(0)
    return Image.open(buf).convert("RGB")


def _build_views(mode: str):
    from torchvision import transforms as T

    norm = T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    squish = T.Compose([T.Resize((224, 224)), T.ToTensor(), norm])
    crop = T.Compose([T.Resize(256), T.CenterCrop(224), T.ToTensor(), norm])

    if mode == "orig":
        return [squish]
    if mode == "q92":
        return [lambda im: squish(_reencode_q92(im))]
    if mode == "tta_hflip":
        return [squish, lambda im: squish(ImageOps.mirror(im))]
    if mode == "crop256":
        return [crop]
    if mode == "tta_4view":
        return [
            squish,
            lambda im: squish(ImageOps.mirror(im)),
            crop,
            lambda im: crop(ImageOps.mirror(im)),
        ]
    raise ValueError(f"지원하지 않는 mode: {mode}")


def summarize_logits(logits, targets, classes, temperature: float = 1.0):
    import torch

    logits_t = torch.as_tensor(logits, dtype=torch.float32)
    targets_t = torch.as_tensor(targets, dtype=torch.long)
    probs = torch.softmax(logits_t / temperature, dim=1)
    top3 = torch.argsort(probs, dim=1, descending=True)[:, :3]
    top1_ok = (top3[:, 0] == targets_t)
    top3_ok = torch.tensor([int(targets_t[i]) in top3[i].tolist() for i in range(len(targets_t))])
    main_ok = torch.tensor([
        SUBCATEGORY_TO_MAIN.get(classes[int(top3[i, 0])]) == SUBCATEGORY_TO_MAIN.get(classes[int(targets_t[i])])
        for i in range(len(targets_t))
    ])
    conf = probs.max(dim=1).values
    sure = conf >= SURE_CONFIDENCE
    sure_n = int(sure.sum().item())
    sure_acc = float(top1_ok[sure].float().mean().item()) if sure_n else 0.0
    hi_err = int((sure & ~top1_ok).sum().item())
    nll = float(torch.nn.functional.cross_entropy(logits_t / temperature, targets_t).item())
    ece = compute_ece(probs, targets_t)
    n = len(targets_t)
    return {
        "n": n,
        "top1_correct": int(top1_ok.sum().item()),
        "top1_acc": round(float(top1_ok.float().mean().item()), 4),
        "top3_correct": int(top3_ok.sum().item()),
        "top3_acc": round(float(top3_ok.float().mean().item()), 4),
        "main_correct": int(main_ok.sum().item()),
        "main_acc": round(float(main_ok.float().mean().item()), 4),
        "ece": round(ece, 4),
        "nll": round(nll, 4),
        "sure_threshold": SURE_CONFIDENCE,
        "sure_count": sure_n,
        "sure_acc": round(sure_acc, 4),
        "high_conf_errors": hi_err,
        "temperature": round(float(temperature), 4),
    }


def evaluate(checkpoint: Path, images_dir: Path, csv_path: Path, modes: list[str]):
    import PIL
    import torch
    import torchvision
    from torchvision import models

    rows = load_holdout_rows(csv_path)
    missing = [img_id for img_id, _ in rows if not (images_dir / f"{img_id}.jpg").exists()]
    if missing:
        raise FileNotFoundError(f"이미지 {len(missing)}장 누락 (예: {missing[:3]})")

    ck = torch.load(checkpoint, map_location="cpu")
    classes = [canonical_subcategory(c) for c in ck["classes"]]
    cls_to_idx = {c: i for i, c in enumerate(classes)}
    temperature = float(ck.get("temperature", 1.0))

    model = models.efficientnet_b0(weights=None)
    model.classifier[1] = torch.nn.Linear(model.classifier[1].in_features, len(classes))
    model.load_state_dict(ck["state_dict"])
    model.eval()

    imgs = [(img_id, label, open_upright(images_dir / f"{img_id}.jpg")) for img_id, label in rows]
    targets = [cls_to_idx[label] for _, label, _ in imgs]

    results = {}
    with torch.no_grad():
        for mode in modes:
            views = _build_views(mode)
            acc_logits = None
            for fn in views:
                xs = torch.stack([fn(im) for _, _, im in imgs])
                lg = model(xs)
                acc_logits = lg if acc_logits is None else acc_logits + lg
            logits = acc_logits / len(views)
            summary = summarize_logits(logits, targets, classes, temperature=temperature)
            opt_t = fit_temperature(logits, targets)
            summary["optimal_temperature_on_split"] = round(opt_t, 4)
            results[mode] = summary

    return {
        "checkpoint": str(checkpoint),
        "checkpoint_sha256": sha256_file(checkpoint),
        "csv": str(csv_path),
        "csv_sha256": sha256_file(csv_path),
        "versions": {
            "python": sys.version.split()[0],
            "torch": torch.__version__,
            "torchvision": torchvision.__version__,
            "pillow": PIL.__version__,
        },
        "results": results,
    }


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT)
    p.add_argument("--images-dir", type=Path, required=True)
    p.add_argument("--csv", type=Path, default=DEFAULT_CSV)
    p.add_argument("--mode", choices=["orig", "q92", "tta_hflip", "crop256", "tta_4view", "all"], default="orig")
    p.add_argument("--out", type=Path, default=None)
    args = p.parse_args(argv)

    modes = ["orig", "q92", "tta_hflip", "crop256", "tta_4view"] if args.mode == "all" else [args.mode]
    report = evaluate(args.checkpoint, args.images_dir, args.csv, modes)
    for m, s in report["results"].items():
        print(
            f"{m:10s} | Top1={s['top1_correct']}/{s['n']} ({s['top1_acc']*100:5.1f}%) "
            f"| Top3={s['top3_correct']} ({s['top3_acc']*100:5.1f}%) "
            f"| Main={s['main_correct']} ({s['main_acc']*100:5.1f}%) "
            f"| ECE={s['ece']:.4f} | Sure>={s['sure_threshold']}: {s['sure_count']} "
            f"(acc={s['sure_acc']*100:5.1f}%, hi_err={s['high_conf_errors']})"
        )
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print("saved:", args.out)


if __name__ == "__main__":
    main()
