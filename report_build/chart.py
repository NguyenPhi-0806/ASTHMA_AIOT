import csv
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

rows = list(csv.DictReader(open('../Train_last/reports/training_log.csv')))
ep = [int(r['epoch']) for r in rows]
acc = [float(r['accuracy']) for r in rows]
vacc = [float(r['val_accuracy']) for r in rows]
loss = [float(r['loss']) for r in rows]
vloss = [float(r['val_loss']) for r in rows]
best = min(range(len(vloss)), key=lambda i: vloss[i])

PRIMARY = '#1A5276'; ACCENT = '#2E86C1'; ORANGE = '#E67E22'; GRAY = '#7F8C8D'
fig, axes = plt.subplots(1, 2, figsize=(11, 4))
ax = axes[0]
ax.plot(ep, acc, color=ACCENT, lw=2, label='Train Acc')
ax.plot(ep, vacc, color=ORANGE, lw=2, label='Val Acc')
ax.scatter([ep[best]], [vacc[best]], color=ORANGE, zorder=5, s=40)
ax.annotate(f'Tốt nhất: {vacc[best]*100:.2f}% (epoch {ep[best]+1})',
            xy=(ep[best], vacc[best]), xytext=(ep[best]-26, vacc[best]-0.18),
            fontsize=10.5, color=PRIMARY,
            arrowprops=dict(arrowstyle='->', color=GRAY))
ax.set_xlabel('Epoch'); ax.set_ylabel('Độ chính xác')
ax.set_title('Accuracy theo epoch', fontsize=11, color=PRIMARY, fontweight='bold')
ax.legend(loc='lower right', fontsize=10); ax.grid(alpha=0.3)
ax.set_ylim(0.2, 1.0)

ax = axes[1]
ax.plot(ep, loss, color=ACCENT, lw=2, linestyle='--', label='Train Loss')
ax.plot(ep, vloss, color=ORANGE, lw=2, label='Val Loss')
ax.scatter([ep[best]], [vloss[best]], color=ORANGE, zorder=5, s=40)
ax.annotate(f'Tốt nhất: {vloss[best]:.4f} (epoch {ep[best]+1})',
            xy=(ep[best], vloss[best]), xytext=(ep[best]-26, vloss[best]+0.28),
            fontsize=10.5, color=PRIMARY,
            arrowprops=dict(arrowstyle='->', color=GRAY))
ax.set_xlabel('Epoch'); ax.set_ylabel('Loss')
ax.set_title('Loss theo epoch', fontsize=11, color=PRIMARY, fontweight='bold')
ax.legend(loc='upper right', fontsize=10); ax.grid(alpha=0.3)

for a in axes:
    a.spines['top'].set_visible(False); a.spines['right'].set_visible(False)

plt.tight_layout()
plt.savefig('training_curves.png', dpi=200, bbox_inches='tight')
print('saved, best epoch (0-idx):', best)
