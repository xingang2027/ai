"""
CNN 形态识别模型重训脚本（与推理端特征表示严格对齐）

背景：
    旧 checkpoint 在真实特征输入下恒定输出同一类别（Outside Bar, conf=1.000）。
    根因之二是训练输入（7 通道手工 OHLC 特征）与推理输入（FeatureExtractor 的
    63 列工程特征、窗口内 z-score、取前 N 列）完全不一致，且旧脚本用 BCE 多标签
    训练，而推理端用 softmax + argmax。

本脚本做法：
    1. 用 MT5 真实数据，走 FeatureExtractor.extract_all_features 提取同样的特征；
    2. 按 ModelEnsemble._normalize_features 同样的规则剔除时间戳列、窗口内 z-score、裁剪 ±10；
    3. 只取前 N 列 —— 与推理端 features_array[-50:, :cnn_input_channels] 完全对应；
    4. 用 PatternDetector 规则给窗口最后一根 K 线打单标签，CrossEntropy 训练
       （与推理端 softmax + argmax 一致）；
    5. 训练后检查各类预测分布，确认不塌缩。

输出：models/cnn_enhanced_features_<timestamp>.pth
"""

import sys
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

import numpy as np
import pandas as pd
import torch
import torch.nn as nn
from datetime import datetime
from collections import Counter

from src.ai_models.feature_engineering import FeatureExtractor
from src.ai_models.cnn_pattern_recognizer import (
    CNNPatternRecognizer,
    PatternDetector,
)

# ==================== 配置 ====================
SYMBOL = 'XAUUSD.s'
TIMEFRAME_NAME = 'M15'
BARS = 60000
SEQ_LEN = 50
INPUT_CHANNELS = 32          # 与推理端取前 32 列一致
EPOCHS = 30
BATCH_SIZE = 64
LR = 5e-4
WEIGHT_DECAY = 1e-4
PATIENCE = 6
SEED = 42
# Doji 原始阈值 0.001（实体 < 0.1% 振幅）在 M15 上只有 0.6% 样本，模型学不到；
# 放宽到 2% 振幅，仍远小于锤子/流星的 25% 上限，不会吞掉这两类
DOJI_THRESHOLD = 0.02
# 训练集每类最少样本数（不足则重复采样补齐，配合每轮高斯噪声增强）
OVER_TARGET = 1500
AUG_NOISE = 0.03

PATTERN_NAMES = ['Doji', 'Hammer', 'Shooting Star', 'Bull Engulfing',
                 'Bear Engulfing', 'Inside Bar', 'Outside Bar']

np.random.seed(SEED)
torch.manual_seed(SEED)


def log(msg: str):
    print(msg, flush=True)


# ==================== 1. 取数据 ====================
def load_mt5_data() -> pd.DataFrame:
    import MetaTrader5 as mt5

    tf_map = {
        'M5': mt5.TIMEFRAME_M5,
        'M15': mt5.TIMEFRAME_M15,
        'M30': mt5.TIMEFRAME_M30,
        'H1': mt5.TIMEFRAME_H1,
        'H4': mt5.TIMEFRAME_H4,
    }

    if not mt5.initialize():
        raise RuntimeError(f"MT5 初始化失败: {mt5.last_error()}")

    if mt5.symbol_info(SYMBOL) is None:
        mt5.shutdown()
        raise RuntimeError(f"品种不存在: {SYMBOL}")

    mt5.symbol_select(SYMBOL, True)
    rates = mt5.copy_rates_from_pos(SYMBOL, tf_map[TIMEFRAME_NAME], 0, BARS)
    mt5.shutdown()

    if rates is None or len(rates) == 0:
        raise RuntimeError(f"未取到 {SYMBOL} {TIMEFRAME_NAME} 数据")

    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    # FeatureExtractor._extract_technical_features 直接读 df['volume']，
    # MT5 返回的是 tick_volume，这里补一列（保留 tick_volume 列以对齐推理端列序）
    df['volume'] = df['tick_volume']

    log(f"✅ 数据: {len(df)} 根 {SYMBOL} {TIMEFRAME_NAME}  "
        f"({df['time'].iloc[0]} ~ {df['time'].iloc[-1]})")
    return df


# ==================== 2. 特征 + 标准化（与推理端一致）====================
def build_feature_matrix(df: pd.DataFrame):
    extractor = FeatureExtractor()
    feats = extractor.extract_all_features(df)

    cols = [c for c in extractor.feature_names if c in feats.columns]
    arr = feats[cols].to_numpy(dtype=np.float64)
    arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)

    # 与 ModelEnsemble._normalize_features 相同的剔除规则：|列均值| > 1e8 视为时间戳/序列号
    mu_global = np.nanmean(arr, axis=0)
    valid = np.abs(mu_global) < 1e8
    dropped = [c for c, ok in zip(cols, valid) if not ok]
    if dropped:
        log(f"🔧 剔除非特征列: {dropped}")
    cols = [c for c, ok in zip(cols, valid) if ok]
    arr = arr[:, valid].astype(np.float32)

    if arr.shape[1] < INPUT_CHANNELS:
        raise RuntimeError(f"可用特征列不足 {INPUT_CHANNELS}: {arr.shape[1]}")

    used_cols = cols[:INPUT_CHANNELS]
    log(f"✅ 特征矩阵: {arr.shape}，CNN 取前 {INPUT_CHANNELS} 列")
    for i, name in enumerate(used_cols):
        log(f"   [{i:02d}] {name}")
    return arr[:, :INPUT_CHANNELS], used_cols


def normalize_window(window: np.ndarray) -> np.ndarray:
    """窗口内 z-score + 裁剪 ±10（与 ModelEnsemble._normalize_features 等价）"""
    mu = np.nanmean(window, axis=0)
    sd = np.nanstd(window, axis=0)
    mu = np.where(np.isfinite(mu), mu, 0.0)
    sd = np.where(np.isfinite(sd) & (sd > 0), sd, 1.0)
    out = (window - mu) / sd
    return np.clip(out, -10.0, 10.0).astype(np.float32)


# ==================== 3. 标签 ====================
def label_bar(detector: PatternDetector, prev, curr, doji_threshold: float = DOJI_THRESHOLD) -> int:
    """与 CNNPatternWrapper._detect_and_label 相同的优先级；无形态返回 -1

    仅调整 Doji 阈值（训练标注侧），不改 PatternDetector 的默认值，避免影响其他调用方。
    """
    po, ph, pl, pc = prev
    o, h, l, c = curr

    if detector.detect_doji(o, h, l, c, threshold=doji_threshold):
        return 0
    if detector.detect_hammer(o, h, l, c):
        return 1
    if detector.detect_shooting_star(o, h, l, c):
        return 2
    engulf = detector.detect_engulfing(po, ph, pl, pc, o, h, l, c)
    if engulf == 'bullish':
        return 3
    if engulf == 'bearish':
        return 4
    if detector.detect_inside_bar(po, ph, pl, pc, o, h, l, c):
        return 5
    if detector.detect_outside_bar(po, ph, pl, pc, o, h, l, c):
        return 6
    return -1


def build_dataset(feat: np.ndarray, df: pd.DataFrame):
    detector = PatternDetector()
    o = df['open'].to_numpy()
    h = df['high'].to_numpy()
    l = df['low'].to_numpy()
    c = df['close'].to_numpy()

    X, y = [], []
    counts = Counter()
    for i in range(SEQ_LEN, len(feat)):
        label = label_bar(
            detector,
            (o[i - 2], h[i - 2], l[i - 2], c[i - 2]),
            (o[i - 1], h[i - 1], l[i - 1], c[i - 1]),
        )
        if label < 0:
            continue
        X.append(normalize_window(feat[i - SEQ_LEN:i]).T)  # (channels, seq_len)
        y.append(label)
        counts[label] += 1

    X = np.asarray(X, dtype=np.float32)
    y = np.asarray(y, dtype=np.int64)
    log(f"✅ 样本: {X.shape}")
    for idx, name in enumerate(PATTERN_NAMES):
        n = counts.get(idx, 0)
        log(f"   {name:16s}: {n:5d} ({n / max(len(y), 1) * 100:5.1f}%)")
    return X, y


# ==================== 4. 训练 ====================
def main():
    df = load_mt5_data()
    feat, used_cols = build_feature_matrix(df)
    X, y = build_dataset(feat, df)

    if len(X) < 500:
        raise RuntimeError(f"样本太少（{len(X)}），无法训练")

    split = int(len(X) * 0.8)
    X_tr, X_te = X[:split], X[split:]
    y_tr, y_te = y[:split], y[split:]
    log(f"✅ 训练集 {len(X_tr)} / 测试集 {len(X_te)}（按时间顺序切分）")

    # 训练集重采样：少数类（Doji / Bear Engulfing）复制补齐到 OVER_TARGET
    # 只动训练集，测试集保持真实分布，指标才有意义
    rng = np.random.default_rng(SEED)
    X_bal, y_bal = [X_tr], [y_tr]
    for cls in range(len(PATTERN_NAMES)):
        idx = np.where(y_tr == cls)[0]
        n = len(idx)
        if 0 < n < OVER_TARGET:
            extra = rng.choice(idx, size=OVER_TARGET - n, replace=True)
            X_bal.append(X_tr[extra])
            y_bal.append(np.full(len(extra), cls, dtype=np.int64))
            log(f"   ↻ {PATTERN_NAMES[cls]:16s} {n:5d} → {OVER_TARGET}")
        elif n == 0:
            log(f"   ⚠️ {PATTERN_NAMES[cls]:16s} 训练集无样本，无法重采样")
    X_tr, y_tr = np.concatenate(X_bal), np.concatenate(y_bal)
    log(f"✅ 重采样后训练集: {X_tr.shape}")

    # 重采样已把类别拉平，不再叠加类别权重（上一轮 1/freq 权重曾导致验证 loss 发散）
    weights = np.ones(len(PATTERN_NAMES), dtype=np.float32)
    log("⚖️ 类别权重: 均匀（由重采样完成平衡）")

    device = 'cuda' if torch.cuda.is_available() else 'cpu'
    model = CNNPatternRecognizer(
        input_channels=INPUT_CHANNELS,
        num_patterns=len(PATTERN_NAMES),
        seq_length=SEQ_LEN,
        device=device,
        use_attention=True,
        num_heads=8,
    )

    Xtr_t = torch.from_numpy(X_tr)
    ytr_t = torch.from_numpy(y_tr)
    Xte_t = torch.from_numpy(X_te).to(device)
    yte_t = torch.from_numpy(y_te).to(device)

    # label_smoothing：避免 softmax 饱和成 1.000 这类极端置信度
    criterion = nn.CrossEntropyLoss(
        weight=torch.tensor(weights, dtype=torch.float32, device=device),
        label_smoothing=0.05,
    )
    optimizer = torch.optim.Adam(model.parameters(), lr=LR, weight_decay=WEIGHT_DECAY)
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(optimizer, mode='min', factor=0.5, patience=3)

    best_val, best_state, bad = float('inf'), None, 0

    for epoch in range(EPOCHS):
        model.train()
        perm = torch.randperm(len(Xtr_t))
        total, nb = 0.0, 0
        correct, seen = 0, 0

        for start in range(0, len(perm), BATCH_SIZE):
            idx = perm[start:start + BATCH_SIZE]
            if len(idx) < 2:      # BatchNorm 需要 batch>1
                continue
            xb = Xtr_t[idx].to(device)
            yb = ytr_t[idx].to(device)

            # 高斯噪声增强：缓解训练集 95% / 验证集 70% 的过拟合
            xb = xb + torch.randn_like(xb) * AUG_NOISE

            logits = model(xb)
            loss = criterion(logits, yb)

            optimizer.zero_grad()
            loss.backward()
            optimizer.step()

            total += loss.item()
            nb += 1
            correct += (logits.argmax(1) == yb).sum().item()
            seen += yb.numel()

        train_loss, train_acc = total / max(nb, 1), correct / max(seen, 1)

        model.eval()
        with torch.no_grad():
            val_logits = model(Xte_t)
            val_loss = criterion(val_logits, yte_t).item()
            val_acc = (val_logits.argmax(1) == yte_t).float().mean().item()
        scheduler.step(val_loss)

        log(f"Epoch {epoch + 1:02d}/{EPOCHS}  train_loss={train_loss:.4f} train_acc={train_acc:.3f}  "
            f"val_loss={val_loss:.4f} val_acc={val_acc:.3f}  lr={optimizer.param_groups[0]['lr']:.6f}")

        if val_loss < best_val - 1e-4:
            best_val, bad = val_loss, 0
            best_state = {k: v.detach().clone() for k, v in model.state_dict().items()}
        else:
            bad += 1
            if bad >= PATIENCE:
                log(f"⏹️ 早停于 epoch {epoch + 1}")
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    model.eval()

    # ==================== 5. 验证不塌缩 ====================
    with torch.no_grad():
        logits = model(Xte_t)
        probs = torch.softmax(logits, dim=1)
        preds = probs.argmax(1)

    log("\n===== 测试集评估 =====")
    log(f"整体准确率: {(preds == yte_t).float().mean().item():.2%}")
    log(f"平均最大概率: {probs.max(1).values.mean().item():.3f}   最高: {probs.max(1).values.max().item():.3f}")

    pred_dist = Counter(preds.cpu().numpy().tolist())
    log("\n预测分布（argmax 占比）:")
    for idx, name in enumerate(PATTERN_NAMES):
        n = pred_dist.get(idx, 0)
        log(f"   {name:16s}: {n:5d} ({n / max(len(preds), 1) * 100:5.1f}%)")

    log("\n各类召回率:")
    for idx, name in enumerate(PATTERN_NAMES):
        mask = (yte_t == idx)
        n = int(mask.sum().item())
        if n == 0:
            log(f"   {name:16s}: 测试集无样本")
            continue
        rec = (preds[mask] == idx).float().mean().item()
        log(f"   {name:16s}: {rec:6.1%} ({n} 样本)")

    # 混淆矩阵（行=真实，列=预测）
    log("\n混淆矩阵（行=真实 / 列=预测）:")
    log("   " + " " * 16 + "".join(f"{n[:10]:>11s}" for n in PATTERN_NAMES))
    conf_mat = np.zeros((len(PATTERN_NAMES), len(PATTERN_NAMES)), dtype=int)
    for t, p in zip(yte_t.cpu().numpy(), preds.cpu().numpy()):
        conf_mat[t, p] += 1
    for idx, name in enumerate(PATTERN_NAMES):
        log(f"   {name:16s}" + "".join(f"{v:11d}" for v in conf_mat[idx]))

    log("\n变化性测试（推理路径 predict_pattern，不同时间窗）:")
    outputs = []
    step = max(1, len(X_te) // 6)
    for k in range(6):
        i = min(k * step, len(X_te) - 1)
        # predict_pattern 期望 (seq_len, channels)，内部会自行转置为 (channels, seq_len)
        name, conf = model.predict_pattern(X_te[i].T)
        outputs.append((name, conf))
        log(f"   窗口#{k}: {name}  conf={conf:.3f}")
    unique = len({o[0] for o in outputs})
    log(f"   → 不同输出类别数: {unique}")

    if len(pred_dist) < 3 or max(pred_dist.values()) / len(preds) > 0.9:
        log("⚠️ 预测分布仍不均衡，模型可能未充分学习，谨慎启用")
    else:
        log("✅ 预测分布正常（至少 3 类被预测，单一类别占比 < 90%）")

    # ==================== 6. 保存 ====================
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    path = os.path.join(PROJECT_ROOT, 'models', f'cnn_enhanced_features_{timestamp}.pth')
    model.save(path)
    log(f"\n📁 已保存: {path}")
    log(f"   训练用特征列（前 {INPUT_CHANNELS}）: {used_cols}")


if __name__ == '__main__':
    main()
