#!/usr/bin/env python3
"""Ve 3 bieu do do phan giai cao (300 DPI) tu so lieu that trong repo
cho Bao cao Word va Slide bao ve (Defense_Package/figures/)."""
import os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "Defense_Package", "figures")
os.makedirs(OUT, exist_ok=True)

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.25,
    "grid.linestyle": "--",
})

# --- Fig 1: 5-fold AUC progression ---
labels = [
    "Baseline\n(v9/v11)\n104 KB",
    "v12_reg\n(+Mixup/L2)\n104.6 KB",
    "v12_arch\n(3x5+SE+Dual)\n175.5 KB",
    "v13_m1\n(+PatBal+Focal)\n175.5 KB",
    "v13_kd\n(+KD ICBHI)\n175.5 KB",
    "v14_hflung\n(+HF_Lung+KD)\n175.5 KB",
]
means = [0.6932, 0.7192, 0.7545, 0.7650, 0.7723, 0.7856]
stds = [0.0781, 0.1155, 0.0836, 0.0870, 0.0803, 0.0924]
colors = ["#94a3b8", "#64748b", "#3b82f6", "#2563eb", "#0d9488", "#0f766e"]

fig, ax = plt.subplots(figsize=(9.5, 4.8), dpi=300)
x = np.arange(len(labels))
bars = ax.bar(x, means, yerr=stds, capsize=5, width=0.58, color=colors,
              edgecolor="#1e293b", linewidth=0.7, error_kw={"ecolor": "#334155", "lw": 1.2})
ax.axhline(0.8056, color="#d97706", linestyle="--", linewidth=1.6,
           label="Teacher MobileNetV2 (~9 MB, Colab): 0.8056")
for bar, m in zip(bars, means):
    ax.text(bar.get_x() + bar.get_width() / 2, m + 0.012, f"{m:.4f}",
            ha="center", va="bottom", fontsize=9.5, fontweight="bold", color="#0f172a")
ax.set_xticks(x)
ax.set_xticklabels(labels, fontsize=8.8)
ax.set_ylim(0.50, 0.94)
ax.set_ylabel("Wheeze ROC-AUC (5-fold ICBHI sạch)", fontsize=10.5, fontweight="bold")
ax.set_title("Tiến hóa hiệu năng TinyML trên 5-fold tách bệnh nhân (118 BN ICBHI, +9.24 điểm AUC)",
             fontsize=11.5, fontweight="bold", pad=12)
ax.legend(loc="upper left", frameon=True, fontsize=9)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "fig1_5fold_progression.png"), dpi=300)
plt.close()

# --- Fig 2: 4 Controlled A/B Tests ---
ab_names = [
    "Bỏ SPRSound\n(nhi khoa 8 kHz)",
    "Tắt noise_pool\n(ICBHI sạch 1x)",
    "DSP C4 (40 Mel,\nFFT 2048, pre=0)",
    "BOARD_REPEAT\n2 -> 8 (quá khớp)",
]
deltas = [-0.0018, -0.0029, -0.0501, -0.0855]
ab_colors = ["#64748b", "#64748b", "#dc2626", "#b91c1c"]

fig, ax = plt.subplots(figsize=(8.2, 4.2), dpi=300)
y_pos = np.arange(len(ab_names))
bars = ax.barh(y_pos, deltas, height=0.52, color=ab_colors, edgecolor="#1e293b", linewidth=0.7)
ax.axvline(0, color="#0f172a", linewidth=1.1)
for bar, d in zip(bars, deltas):
    ax.text(d - 0.003, bar.get_y() + bar.get_height() / 2, f"{d:+.4f}",
            ha="right", va="center", fontsize=9.5, fontweight="bold", color="#7f1d1d")
ax.set_yticks(y_pos)
ax.set_yticklabels(ab_names, fontsize=9.5)
ax.invert_yaxis()
ax.set_xlim(-0.115, 0.015)
ax.set_xlabel("Chênh lệch Wheeze AUC (ΔAUC so với cấu hình gốc)", fontsize=10, fontweight="bold")
ax.set_title("4 Thực nghiệm A/B có kiểm soát (cùng split bệnh nhân, bác bỏ giả thuyết sai)",
             fontsize=11, fontweight="bold", pad=10)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "fig2_ab_experiments.png"), dpi=300)
plt.close()

# --- Fig 3: Baseline vs v14_hflung across 4 key metrics ---
metrics = ["Wheeze AUC", "Normal Recall", "Precision @0.3132", "Board Cough Recall"]
base_vals = [69.32, 73.93, 48.06, 88.00]
v14_vals = [78.56, 90.10, 61.62, 90.86]

fig, ax = plt.subplots(figsize=(8.4, 4.4), dpi=300)
x = np.arange(len(metrics))
w = 0.34
b1 = ax.bar(x - w / 2, base_vals, w, label="Baseline (5-fold sạch)", color="#94a3b8", edgecolor="#1e293b", lw=0.7)
b2 = ax.bar(x + w / 2, v14_vals, w, label="v14_hflung (175.5 KB ESP32)", color="#0f766e", edgecolor="#1e293b", lw=0.7)
for bars_g in (b1, b2):
    for bar in bars_g:
        h = bar.get_height()
        ax.text(bar.get_x() + bar.get_width() / 2, h + 1.2, f"{h:.1f}%",
                ha="center", va="bottom", fontsize=9, fontweight="bold")
ax.set_xticks(x)
ax.set_xticklabels(metrics, fontsize=9.5, fontweight="bold")
ax.set_ylim(0, 105)
ax.set_ylabel("Phần trăm (%)", fontsize=10, fontweight="bold")
ax.set_title("So sánh toàn diện Baseline vs v14_hflung trên 5-fold tách bệnh nhân",
             fontsize=11.5, fontweight="bold", pad=10)
ax.legend(loc="upper left", frameon=True, fontsize=9.5)
plt.tight_layout()
plt.savefig(os.path.join(OUT, "fig3_metrics_v14_vs_base.png"), dpi=300)
plt.close()

print("Generated 3 figures in", OUT)
