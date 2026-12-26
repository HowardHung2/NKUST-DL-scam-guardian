"""Binary detection metrics shared by the eval scripts and the results page.

Positive class = scam. With warn=True a yellow light counts as a warning
(the user is told to be careful), else only red counts.
"""

from __future__ import annotations


def metrics(rows: list[dict], key: str, warn: bool = True) -> dict:
    pos = {"red", "yellow"} if warn else {"red"}
    tp = sum(r["label"] == "scam" and r[key] in pos for r in rows)
    fp = sum(r["label"] == "legit" and r[key] in pos for r in rows)
    fn = sum(r["label"] == "scam" and r[key] not in pos for r in rows)
    tn = sum(r["label"] == "legit" and r[key] not in pos for r in rows)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {
        "n": len(rows), "acc": (tp + tn) / len(rows) if rows else 0.0, "precision": prec, "recall": rec,
        "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
        "fpr": fp / (fp + tn) if fp + tn else 0.0, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }
