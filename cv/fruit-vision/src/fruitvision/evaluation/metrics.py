import numpy as np
from sklearn.metrics import (accuracy_score, confusion_matrix, precision_recall_fscore_support,
                             roc_auc_score)


def compute_metrics(y: np.ndarray, p: np.ndarray, threshold: float) -> dict:
    pred = (p >= threshold).astype(int)
    precision, recall, f1, _ = precision_recall_fscore_support(y, pred, average="binary", zero_division=0)
    tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0, 1]).ravel()
    return {"threshold": float(threshold), "samples": int(len(y)),
            "accuracy": float(accuracy_score(y, pred)), "precision": float(precision),
            "recall": float(recall), "f1": float(f1),
            "roc_auc": float(roc_auc_score(y, p)) if len(set(y.tolist())) == 2 else None,
            "confusion_matrix": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)}}


def select_threshold(y: np.ndarray, p: np.ndarray, target_precision: float) -> tuple[float, bool]:
    """Best recall among thresholds meeting the target precision. Returns (threshold, target_met).

    Falls back to the best-F1 threshold when the target is unreachable.
    """
    candidates = np.unique(p)
    scored = [(t, compute_metrics(y, p, t)) for t in candidates]
    ok = [(t, m) for t, m in scored if m["precision"] >= target_precision and m["recall"] > 0]
    if ok:
        # Select highest F1 (then recall, then highest margin threshold) among thresholds meeting target precision
        t = max(ok, key=lambda s: (s[1]["f1"], s[1]["recall"], s[0]))[0]
        met = True
    else:
        t, met = max(scored, key=lambda s: s[1]["f1"])[0], False
    # put the cut midway to the next lower score, so tiny numeric drift cannot flip it
    below = candidates[candidates < t]
    return float((t + below.max()) / 2 if below.size else t), met
