"""EfficientNet-B0 의류 분류기 학습.

데이터 폴더는 scripts/prepare_dataset.py 로 만든다.
  dataset_sub/train/반팔 티셔츠, 긴팔 티셔츠, ... 플랫슈즈      (42종)

사용 예
  python scripts/train_classifier.py --data dataset_sub --epochs 10
  python scripts/train_classifier.py --data dataset_sub --epochs 10 --unfreeze-blocks 2
  python scripts/train_classifier.py --data dataset_sub --cache-features --unfreeze-blocks 2 --epochs 15   # GPU 없을 때
  python scripts/train_classifier.py --data dataset_sub --cache-features --unfreeze-blocks 2 --epochs 15 --aug-copies 1  # 현재 모델

동작
- 학습 전 클래스명 검사: 규칙표에 없는 클래스 폴더가 있으면 중단
- train/val 클래스 목록이 다르면 중단: ImageFolder는 폴더 기준으로 번호를 매겨서,
  val에 클래스 하나만 빠져도 번호가 어긋나 정확도가 엉터리로 계산된다
- --unfreeze-blocks: 비슷한 세부분류(셔츠/블라우스 등)를 구분하려면 마지막 블록 몇 개를 같이 학습
- 최고 성능 epoch의 클래스별 정확도·혼동행렬·출처별 정확도를 models/에 CSV로 저장
- --cache-features: 사전학습 backbone으로 이미지마다 특징을 '한 번만' 뽑아 저장하고 뒷부분만 학습.
  CPU에서도 수만 장을 한 시간 안에 학습할 수 있다 (좌우 반전본도 같이 뽑아 증강).
  --aug-copies N 이면 사진마다 무작위 변형본(90·180·270도 회전, ±20도 기울기, 자르기, 밝기·색, 흐림)을 N벌 더 뽑는다.
  특징을 미리 뽑는 방식이라 epoch마다 새 변형을 만들지는 못하고, 정해진 변형본을 함께 학습한다.
  --unfreeze-blocks 2 와 같이 쓰면 마지막 블록 2개도 함께 학습한다 (중간 특징 맵을 저장).
  클래스 수 불균형은 손실 가중치(1/√장수)로 보정하고, 클래스 평균 정확도(macro)로 최고 epoch를 고른다.
  매 epoch 학습 사진 표본(5,000장) 정확도도 출력한다. 검증 정확도와 차이가 크게 벌어지면 과적합이다.
  저장 형식은 일반 학습과 같아 앱(core/vision.py)이 그대로 읽는다.
"""
from pathlib import Path
import argparse
import csv
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.taxonomy import SUBCATEGORY_TO_MAIN  # noqa: E402

TASK = "subcategory"  # 체크포인트에 같이 저장 (앱이 모델 종류를 표시할 때 씀)


def check_classes(train_classes, val_classes):
    known = set(SUBCATEGORY_TO_MAIN)
    unknown = [c for c in train_classes if c not in known]
    if unknown:
        raise SystemExit(f"규칙표(data/clothing_taxonomy.csv)에 없는 클래스 폴더: {unknown}")
    if list(train_classes) != list(val_classes):
        missing = sorted(set(train_classes) ^ set(val_classes))
        raise SystemExit(f"train/val 클래스 폴더가 다릅니다 (번호가 어긋남): {missing}")


def accuracies(confusion):
    """(전체 정확도, 클래스 평균 정확도). 클래스 평균은 장수가 적은 클래스도 똑같이 센다."""
    k = len(confusion)
    total = sum(map(sum, confusion))
    acc = sum(confusion[i][i] for i in range(k)) / max(total, 1)
    per = [confusion[i][i] / sum(confusion[i]) for i in range(k) if sum(confusion[i])]
    return acc, (sum(per) / len(per) if per else 0.0)


def save_reports(models_dir, classes, confusion):
    with open(models_dir / "classifier_per_class.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["class", "n_val", "accuracy"])
        for i, c in enumerate(classes):
            n_i = sum(confusion[i])
            w.writerow([c, n_i, f"{confusion[i][i] / n_i:.4f}" if n_i else ""])
    with open(models_dir / "classifier_confusion.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["정답\\예측"] + list(classes))
        for i, c in enumerate(classes):
            w.writerow([c] + confusion[i])


def save_source_report(models_dir, ds, truth, pred):
    """출처별 val 정확도. prepare_dataset.py 가 파일명 앞에 붙인 출처(kream_..., grigorev_...)로 나눈다.
    폰 사진(grigorev)과 상품컷(kream, fpi …)의 차이를 보려는 것."""
    by = {}
    for (path, _), t, p in zip(ds.samples, truth, pred):
        src = Path(path).name.split("_", 1)[0]
        n, ok = by.get(src, (0, 0))
        by[src] = (n + 1, ok + (t == p))
    with open(models_dir / "classifier_by_source.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["source", "n_val", "accuracy"])
        for src, (n, ok) in sorted(by.items()):
            w.writerow([src, n, f"{ok / n:.4f}"])
            print(f"  {src}: {ok / n:.3f} ({n}장)")


def class_weights(targets, k):
    """클래스 수 불균형 보정 가중치(1/√장수, 평균 1 정규화). 캐시·일반 학습 공통."""
    import torch
    t = torch.as_tensor(targets, dtype=torch.long)
    counts = torch.bincount(t, minlength=k).float()
    w = 1.0 / counts.clamp(min=1).sqrt()
    return w / w.mean()


def compute_ece(probs, targets, n_bins=10):
    """Expected Calibration Error (ECE): 구간별 평균 확신도와 실제 정답률의 가중 절대 오차."""
    import torch
    probs = torch.as_tensor(probs, dtype=torch.float32)
    targets = torch.as_tensor(targets, dtype=torch.long)
    conf, pred = probs.max(dim=1)
    correct = (pred == targets).float()
    n = len(targets)
    if n == 0:
        return 0.0
    ece = 0.0
    for b in range(n_bins):
        lo, hi = b / n_bins, (b + 1) / n_bins
        mask = (conf >= lo) & (conf < hi if b < n_bins - 1 else conf <= hi)
        cnt = int(mask.sum().item())
        if cnt:
            ece += (cnt / n) * abs(float(correct[mask].mean().item()) - float(conf[mask].mean().item()))
    return float(ece)


def fit_temperature(logits, targets):
    """Guo et al. (ICML 2017) Temperature Scaling: NLL을 최소화하는 단일 온도 T > 0."""
    import torch
    logits_t = torch.as_tensor(logits, dtype=torch.float32).detach()
    targets_t = torch.as_tensor(targets, dtype=torch.long).detach()
    log_t = torch.zeros(1, requires_grad=True)
    opt = torch.optim.LBFGS([log_t], lr=0.1, max_iter=100)
    nll = torch.nn.CrossEntropyLoss()

    def closure():
        opt.zero_grad()
        t = torch.exp(log_t).clamp(0.1, 10.0)
        loss = nll(logits_t / t, targets_t)
        loss.backward()
        return loss

    opt.step(closure)
    return float(torch.exp(log_t).clamp(0.1, 10.0).item())


def set_frozen_eval(model, n_free):
    """고정된 backbone 앞단 블록은 BatchNorm 통계가 학습 배치로 덮이지 않게 eval 모드를 유지한다."""
    n_blocks = len(model.features)
    split = max(0, n_blocks - max(0, n_free))
    for i in range(split):
        model.features[i].eval()


def _dataset_signature(ds):
    """이미지 경로·크기·수정시각·라벨 지문. 파일 내용이나 라벨이 바뀌면 캐시를 무효화한다."""
    sig = []
    for p, y in ds.samples:
        st = Path(p).stat()
        sig.append((p, st.st_size, st.st_mtime_ns, int(y)))
    return sig


def extract_features(encode, ds, batch_size, flip, cache_path, meta=None, num_workers=None):
    """ImageFolder 전체를 encode(고정된 앞부분)에 통과시킨 (특징, 라벨). 지문·설정이 같으면 캐시 재사용."""
    import torch
    from torch.utils.data import DataLoader

    sig = _dataset_signature(ds)
    meta = meta or {}
    if cache_path.exists():
        cached = torch.load(cache_path, map_location="cpu")
        if cached.get("signature") == sig and cached.get("meta") == meta:
            return cached["x"], cached["y"]
    if num_workers is None:
        num_workers = 0 if sys.platform == "win32" else 2
    loader = DataLoader(ds, batch_size=batch_size, num_workers=num_workers)
    xs, ys, done = [], [], 0
    with torch.no_grad():
        for x, y in loader:
            if flip:
                x = torch.flip(x, dims=[3])
            xs.append(encode(x))
            ys.append(y)
            done += len(y)
            if done % (batch_size * 20) < batch_size:
                print(f"  특징 추출 {done}/{len(ds)}", flush=True)
    x, y = torch.cat(xs), torch.cat(ys)
    torch.save({"signature": sig, "meta": meta, "x": x, "y": y}, cache_path)
    return x, y


def random_variant(norm):
    """--aug-copies 용 무작위 변형: 돌아간 사진(90·180·270도)·기운 사진·일부만 찍힌 사진·조명 차이·흐린 사진 흉내."""
    from torchvision import transforms as T
    turn = T.RandomChoice([T.RandomRotation((a, a), expand=True, fill=255) for a in (90, 180, 270)])
    return T.Compose([
        T.RandomApply([turn], p=0.25),
        T.RandomApply([T.RandomRotation(20, fill=255)], p=0.5),
        T.RandomResizedCrop(224, scale=(0.6, 1.0), ratio=(0.75, 1.33)),
        T.RandomHorizontalFlip(),
        T.ColorJitter(0.3, 0.3, 0.3, 0.03),
        T.RandomApply([T.GaussianBlur(5, (0.1, 1.5))], p=0.2),
        T.ToTensor(), norm,
    ])


def train_cached(args, train_ds, val_ds, out, models_dir):
    """backbone 앞부분은 고정하고 출력만 한 번 저장해 둔 뒤, 뒷부분(--unfreeze-blocks 개 블록) + 분류층만 학습.
    unfreeze 0 이면 1280차원 풀링 특징 + 분류층, 2 이면 192×7×7 특징 맵(fp16) + 마지막 블록 2개 + 분류층."""
    import copy
    import torch
    from torch import nn
    from torchvision import models

    torch.manual_seed(args.seed)
    model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT).eval()
    n_free = max(0, args.unfreeze_blocks)
    split = len(model.features) - n_free
    frozen, tail = model.features[:split], model.features[split:]

    def encode(x):
        f = frozen(x)
        return torch.flatten(model.avgpool(f), 1) if n_free == 0 else f.half()

    cache_dir = Path(args.data) / ".feature_cache"
    cache_dir.mkdir(exist_ok=True)
    tag = "" if n_free == 0 else f"_b{n_free}"
    base_meta = {"unfreeze_blocks": n_free, "backbone": "efficientnet_b0"}
    print("train 특징 추출 (원본)")
    xtr, ytr = extract_features(encode, train_ds, args.batch_size, False, cache_dir / f"train{tag}.pt",
                                meta={**base_meta, "kind": "orig"})
    if args.flip_aug:
        print("train 특징 추출 (좌우 반전)")
        xf, yf = extract_features(encode, train_ds, args.batch_size, True, cache_dir / f"train_flip{tag}.pt",
                                  meta={**base_meta, "kind": "flip"})
        xtr, ytr = torch.cat([xtr, xf]), torch.cat([ytr, yf])
    if args.aug_copies:
        from torchvision import datasets
        aug_ds = datasets.ImageFolder(train_ds.root, transform=random_variant(train_ds.transform.transforms[-1]))
        for c in range(args.aug_copies):
            # 변형은 seed 로 고정해 캐시를 다시 써도 같은 변형본이 된다 (변형 방식을 바꾸면 캐시 파일을 지울 것)
            print(f"train 특징 추출 (무작위 변형 {c + 1})")
            torch.manual_seed(args.seed + 1000 + c)
            xa, ya = extract_features(encode, aug_ds, args.batch_size, False,
                                      cache_dir / f"train_aug{c + 1}_s{args.seed}{tag}.pt",
                                      meta={**base_meta, "kind": f"aug{c + 1}", "seed": args.seed})
            xtr, ytr = torch.cat([xtr, xa]), torch.cat([ytr, ya])
        torch.manual_seed(args.seed)   # 변형본을 새로 뽑았든 캐시에서 읽었든 같은 학습이 되도록
    print("val 특징 추출")
    xva, yva = extract_features(encode, val_ds, args.batch_size, False, cache_dir / f"val{tag}.pt",
                                meta={**base_meta, "kind": "val"})

    k = len(train_ds.classes)
    class_w = class_weights(ytr, k)
    in_features = model.classifier[1].in_features
    head = nn.Sequential(nn.Dropout(0.3), nn.Linear(in_features, k))

    def forward(xb):
        if n_free:
            xb = torch.flatten(model.avgpool(tail(xb.float())), 1)
        return head(xb)

    groups = [{"params": head.parameters(), "lr": args.lr}]
    if n_free:
        groups.append({"params": tail.parameters(), "lr": args.lr * 0.1})
    opt = torch.optim.AdamW(groups, weight_decay=1e-3)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, args.epochs)) if args.scheduler == "cosine" else None
    loss_fn = nn.CrossEntropyLoss(weight=class_w, label_smoothing=args.label_smoothing)
    batch = 256 if n_free == 0 else 128
    # 과적합 확인용: 반전하지 않은 학습 사진 5,000장 표본의 정확도도 매 epoch 함께 출력 (검증과 같은 평가 모드)
    probe = torch.randperm(len(train_ds), generator=torch.Generator().manual_seed(args.seed))[:5000]
    best, best_acc, best_conf, best_pred, best_logits = -1.0, 0.0, None, None, None
    best_head = best_tail = None
    for epoch in range(args.epochs):
        head.train()
        tail.train()
        perm = torch.randperm(len(ytr))
        for i in range(0, len(perm), batch):
            idx = perm[i:i + batch]
            opt.zero_grad()
            loss_fn(forward(xtr[idx]), ytr[idx]).backward()
            opt.step()
        if scheduler is not None:
            scheduler.step()
        head.eval()
        tail.eval()
        with torch.no_grad():
            logits = torch.cat([forward(xva[i:i + 512]) for i in range(0, len(yva), 512)])
            pred = logits.argmax(1)
            tr_pred = torch.cat([forward(xtr[probe[i:i + 512]]).argmax(1) for i in range(0, len(probe), 512)])
        train_acc = (tr_pred == ytr[probe]).float().mean().item()
        confusion = [[0] * k for _ in range(k)]
        for t, pr in zip(yva.tolist(), pred.tolist()):
            confusion[t][pr] += 1
        acc, macro = accuracies(confusion)
        if macro > best:
            best, best_acc, best_conf, best_pred, best_logits = macro, acc, confusion, pred, logits.detach().cpu()
            best_head = copy.deepcopy(head.state_dict())
            best_tail = copy.deepcopy(tail.state_dict()) if n_free else None
        if n_free or (epoch + 1) % 10 == 0 or epoch == 0:
            print(f"epoch={epoch+1} train_acc={train_acc:.4f} val_acc={acc:.4f} val_macro={macro:.4f}", flush=True)

    raw_ece = compute_ece(torch.softmax(best_logits, dim=1), yva)
    opt_t = fit_temperature(best_logits, yva)
    cal_ece = compute_ece(torch.softmax(best_logits / opt_t, dim=1), yva)
    saved_t = opt_t if args.calibrate else 1.0

    # 학습한 부분을 EfficientNet-B0 원래 구조에 넣어 앱(core/vision.py)과 같은 형식으로 저장
    if n_free:
        tail.load_state_dict(best_tail)
    model.classifier[1] = nn.Linear(in_features, k)
    model.classifier[1].load_state_dict({"weight": best_head["1.weight"], "bias": best_head["1.bias"]})
    torch.save({"state_dict": model.state_dict(), "classes": train_ds.classes, "task": TASK,
                "val_accuracy": best_acc, "val_macro_accuracy": best,
                "temperature": saved_t, "calibrated_temperature": opt_t,
                "val_ece_raw": raw_ece, "val_ece_calibrated": cal_ece,
                "mode": f"cached-features, unfreeze={n_free}, scheduler={args.scheduler}"}, out)
    save_reports(models_dir, train_ds.classes, best_conf)
    save_source_report(models_dir, val_ds, yva.tolist(), best_pred.tolist())
    print(f"saved: {out}  (val_acc={best_acc:.4f}, val_macro={best:.4f}, ece={raw_ece:.4f}, opt_T={opt_t:.3f}→{cal_ece:.4f})")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--epochs", type=int, default=5)
    p.add_argument("--batch-size", type=int, default=32)
    p.add_argument("--lr", type=float, default=1e-3)
    p.add_argument("--unfreeze-blocks", type=int, default=0,
                   help="backbone 마지막 N개 블록도 학습 (0=분류층만, 기존 방식)")
    p.add_argument("--cache-features", action="store_true",
                   help="특징을 한 번만 뽑아 두고 분류층만 학습 (GPU 없을 때). --epochs 는 100 정도 권장")
    p.add_argument("--no-flip-aug", dest="flip_aug", action="store_false", help="--cache-features 에서 좌우 반전 증강 끄기")
    p.add_argument("--aug-copies", type=int, default=0,
                   help="--cache-features 에서 사진마다 무작위 변형본(회전·자르기·색·흐림)을 몇 벌 더 뽑아 함께 학습할지")
    p.add_argument("--strong-aug", action="store_true",
                   help="일반(비캐시) 학습에서도 random_variant 동적 증강을 매 epoch 적용")
    p.add_argument("--label-smoothing", type=float, default=0.1,
                   help="CrossEntropyLoss label smoothing (캐시·일반 학습 공통, 기본 0.1)")
    p.add_argument("--scheduler", choices=["none", "cosine"], default="none",
                   help="학습률 스케줄러 (none 또는 cosine)")
    p.add_argument("--calibrate", action="store_true",
                   help="검증 로짓으로 구한 Temperature Scaling 온도 T를 체크포인트에 적용")
    p.add_argument("--out", type=Path, default=None, help="체크포인트 경로 (기본: models/clothing_classifier.pt)")
    p.add_argument("--seed", type=int, default=0)
    args = p.parse_args()

    import copy
    import torch
    from torch import nn
    from torch.utils.data import DataLoader
    from torchvision import datasets, transforms, models

    torch.manual_seed(args.seed)
    norm = transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
    root = Path(args.data)
    plain = transforms.Compose([transforms.Resize((224, 224)), transforms.ToTensor(), norm])
    if args.cache_features:
        train_tf = plain
    elif args.strong_aug:
        train_tf = random_variant(norm)
    else:
        train_tf = transforms.Compose([
            transforms.Resize((224, 224)), transforms.RandomHorizontalFlip(), transforms.RandomRotation(8),
            transforms.ToTensor(), norm,
        ])
    train_ds = datasets.ImageFolder(root / "train", transform=train_tf)
    val_ds = datasets.ImageFolder(root / "val", transform=plain)
    check_classes(train_ds.classes, val_ds.classes)

    models_dir = ROOT / "models"
    models_dir.mkdir(exist_ok=True)
    out = args.out or models_dir / "clothing_classifier.pt"
    if args.cache_features:
        return train_cached(args, train_ds, val_ds, out, out.parent)

    train_loader = DataLoader(train_ds, batch_size=args.batch_size, shuffle=True)
    val_loader = DataLoader(val_ds, batch_size=args.batch_size)
    device = "cuda" if torch.cuda.is_available() else "cpu"

    n_free = max(0, args.unfreeze_blocks)
    model = models.efficientnet_b0(weights=models.EfficientNet_B0_Weights.DEFAULT)
    for param in model.features.parameters():
        param.requires_grad = False
    if n_free > 0:
        for block in list(model.features)[-n_free:]:
            for param in block.parameters():
                param.requires_grad = True
    n = model.classifier[1].in_features
    model.classifier[1] = nn.Linear(n, len(train_ds.classes))
    model.to(device)

    head = [p for p in model.classifier.parameters() if p.requires_grad]
    body = [p for p in model.features.parameters() if p.requires_grad]
    groups = [{"params": head, "lr": args.lr}]
    if body:
        groups.append({"params": body, "lr": args.lr * 0.1})
    optimizer = torch.optim.AdamW(groups, weight_decay=1e-3)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=max(1, args.epochs)) if args.scheduler == "cosine" else None
    k = len(train_ds.classes)
    class_w = class_weights(train_ds.targets, k).to(device)
    loss_fn = nn.CrossEntropyLoss(weight=class_w, label_smoothing=args.label_smoothing)

    best, best_acc, best_conf, best_pred, best_logits, best_state = -1.0, 0.0, None, None, None, None

    for epoch in range(args.epochs):
        model.train()
        set_frozen_eval(model, n_free)
        tr_ok, tr_total = 0, 0
        for x, y in train_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            out_logits = model(x)
            loss = loss_fn(out_logits, y)
            loss.backward()
            optimizer.step()
            tr_ok += int((out_logits.argmax(1) == y).sum().item())
            tr_total += len(y)
        if scheduler is not None:
            scheduler.step()

        model.eval()
        confusion = [[0] * k for _ in range(k)]
        val_logits_list, val_targets_list = [], []
        with torch.no_grad():
            for x, y in val_loader:
                lg = model(x.to(device)).cpu()
                val_logits_list.append(lg)
                val_targets_list.append(y)
                pred = lg.argmax(1)
                for t, pr in zip(y.tolist(), pred.tolist()):
                    confusion[t][pr] += 1
        acc, macro = accuracies(confusion)
        train_acc = tr_ok / max(tr_total, 1)
        print(f"epoch={epoch+1} train_acc={train_acc:.4f} val_acc={acc:.4f} val_macro={macro:.4f}", flush=True)

        if macro > best:
            best, best_acc, best_conf = macro, acc, confusion
            best_logits = torch.cat(val_logits_list)
            best_pred = best_logits.argmax(1)
            best_state = copy.deepcopy(model.state_dict())

    yva = torch.cat(val_targets_list)
    raw_ece = compute_ece(torch.softmax(best_logits, dim=1), yva)
    opt_t = fit_temperature(best_logits, yva)
    cal_ece = compute_ece(torch.softmax(best_logits / opt_t, dim=1), yva)
    saved_t = opt_t if args.calibrate else 1.0
    torch.save({
        "state_dict": best_state, "classes": train_ds.classes,
        "task": TASK, "val_accuracy": best_acc, "val_macro_accuracy": best,
        "temperature": saved_t, "calibrated_temperature": opt_t,
        "val_ece_raw": raw_ece, "val_ece_calibrated": cal_ece,
        "mode": f"end-to-end, unfreeze={n_free}, strong_aug={args.strong_aug}, scheduler={args.scheduler}",
    }, out)
    save_reports(out.parent, train_ds.classes, best_conf)
    save_source_report(out.parent, val_ds, yva.tolist(), best_pred.tolist())
    print(f"saved: {out}  (val_acc={best_acc:.4f}, val_macro={best:.4f}, ece={raw_ece:.4f}, opt_T={opt_t:.3f}→{cal_ece:.4f})")


if __name__ == "__main__":
    main()
