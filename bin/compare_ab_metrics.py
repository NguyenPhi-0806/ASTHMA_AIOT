#!/usr/bin/env python3
"""So sanh 2 arm A/B tren CUNG split: co SPRsound vs bo SPRsound."""
import json
import sys

paths = sys.argv[1:3] if len(sys.argv) >= 3 else [
    "colab_ab_result/v9same_metrics.json",
    "colab_ab_result/v11same_metrics.json",
]
label_a = sys.argv[3] if len(sys.argv) >= 4 else "keep(SPR)"
label_b = sys.argv[4] if len(sys.argv) >= 5 else "drop(SPR)"
a, b = (json.load(open(p)) for p in paths)

keys = [
    ("test_icbhi", "wheeze_auc"),
    ("test_icbhi", "normal_recall"),
    ("test_icbhi", "wheeze_recall"),
    ("test_icbhi/T0.1665", "recall"),
    ("test_icbhi/T0.1665", "precision"),
    ("test_icbhi/T0.3132", "recall"),
    ("test_icbhi/T0.3132", "precision"),
    ("test_coughvid", "cough_recall"),
    ("test_board", "normal_recall"),
    ("test_board", "cough_recall"),
]


def get(d, group, field):
    if "/" in group:
        g, sub = group.split("/")
        return d.get(g, {}).get(sub, {}).get(field)
    return d.get(group, {}).get(field)


print(f"{'metric':<38} {label_a:>12} {label_b:>12} {'delta':>10}")
print("-" * 74)
for group, field in keys:
    x, y = get(a, group, field), get(b, group, field)
    delta = f"{y - x:+.4f}" if isinstance(x, (int, float)) and isinstance(y, (int, float)) else "-"
    fmt = lambda v: f"{v:.4f}" if isinstance(v, float) else str(v)
    print(f"{group + '.' + field:<38} {fmt(x):>12} {fmt(y):>12} {delta:>10}")
print("-" * 74)
print(f"platt {label_a}:", [round(v, 4) for v in a.get("platt", [])])
print(f"platt {label_b}:", [round(v, 4) for v in b.get("platt", [])])
