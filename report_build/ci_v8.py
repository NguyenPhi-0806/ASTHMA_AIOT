"""Khoang tin cay bootstrap 95% cho v8 + so lieu tung lop de dua vao bao cao.

Khac voi cac script truoc: khong chon nguong o day, chi do lai cai da chot
(T=0.40 raw / 0.093 calibrated) va tinh CI. Seed co dinh de tai lap.
"""
import json
import numpy as np
from sklearn.metrics import roc_auc_score, f1_score

OUT = "/home/nht/retrain_work/retrain"
RNG = np.random.default_rng(20261029)
B = 10000


def boot_ci(fn, n, b=B):
    vals = np.empty(b)
    for i in range(b):
        idx = RNG.integers(0, n, n)
        vals[i] = fn(idx)
    return float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5))


def op(p, g, T):
    return float((p[g == 1] >= T).mean()), float((p[g == 0] < T).mean())


# ---------- noi bo ----------
t = np.load(f"{OUT}/test_v8_probs.npz", allow_pickle=True)
y, cls, wz = t["y"], t["cls"], t["wz"][:, 0]
src = t["source"]
pred = cls.argmax(1)
yhat = np.where(wz >= 0.5, 2, pred)  # trinh bay: head wheeze quyet dinh lop 2

acc = float((pred == y).mean())
macro_f1 = float(f1_score(y, pred, average="macro"))
yw = (y == 2).astype(int)
auc = float(roc_auc_score(yw, wz))

boot_acc = boot_ci(lambda i: (pred[i] == y[i]).mean(), len(y), 2000)
boot_f1 = boot_ci(lambda i: f1_score(y[i], pred[i], average="macro"), len(y), 2000)
boot_auc = boot_ci(lambda i: roc_auc_score(yw[i], wz[i]) if len(set(yw[i])) > 1 else 0.5, len(y), 2000)

per_class = {}
for c, name in enumerate(["Normal", "Cough", "Wheeze"]):
    m = y == c
    p_c = (pred[m] == c).mean()
    prec = (pred[pred == c] == c).mean() if (pred == c).any() else 0.0
    f1 = 2 * prec * p_c / max(prec + p_c, 1e-9)
    per_class[name] = dict(n=int(m.sum()), precision=float(prec), recall=float(p_c), f1=float(f1))

cm = [[int(((y == r) & (pred == c)).sum()) for c in range(3)] for r in range(3)]
by_src = {}
for s in sorted(set(src)):
    m = src == s
    by_src[s] = dict(n=int(m.sum()), acc=float((pred[m] == y[m]).mean()),
                     wheeze_auc=float(roc_auc_score((y[m] == 2).astype(int), wz[m]))
                     if len(set(y[m] == 2)) > 1 else None)

# ---------- ngoai sach ----------
e8 = np.load(f"{OUT}/external_v8_clean.npz", allow_pickle=True)
e5 = np.load(f"{OUT}/external_v5_f32_all.npz", allow_pickle=True)
clean = np.load(f"{OUT}/clean_mask.npy")
g = e8["g"]
p8, p5 = e8["p"].astype(float), e5["pw"][clean].astype(float)


def pair(i):
    return roc_auc_score(g[i], p8[i]) - roc_auc_score(g[i], p5[i])


ext_auc = float(roc_auc_score(g, p8))
ext_ci = boot_ci(lambda i: roc_auc_score(g[i], p8[i]), len(g))
d_ci = boot_ci(pair, len(g))
d_mean = float(pair(np.arange(len(g))))

# P(v8 > v5) tren phan phoi bootstrap
d_boot = np.array([pair(RNG.integers(0, len(g), len(g))) for _ in range(2000)])
p_win = float((d_boot > 0).mean())

R8, S8 = op(p8, g, 0.40)
R5, S5 = op(p5, g, 0.40)
boot_r8 = boot_ci(lambda i: (p8[i][g[i] == 1] >= 0.40).mean(), len(g), 2000)
boot_s8 = boot_ci(lambda i: (p8[i][g[i] == 0] < 0.40).mean(), len(g), 2000)


def rec_at_spec(p, g, spec):
    T = np.quantile(p[g == 0], spec)
    return float((p[g == 1] >= T).mean())


boot_r70 = boot_ci(lambda i: rec_at_spec(p8[i], g[i], 0.70), len(g), 2000)

res = dict(
    internal=dict(n=len(y), acc=acc, acc_ci=boot_acc, macro_f1=macro_f1, macro_f1_ci=boot_f1,
                  wheeze_auc=auc, wheeze_auc_ci=boot_auc, per_class=per_class, cm=cm, by_source=by_src),
    external_clean=dict(n=len(g), n_pos=int(g.sum()), auc=ext_auc, auc_ci=ext_ci,
                        recall_at_T40=R8, recall_ci=boot_r8, spec_at_T40=S8, spec_ci=boot_s8,
                        f1_at_T40=2 * R8 * S8 / max(R8 + S8, 1e-9),
                        recall_at_spec70=rec_at_spec(p8, g, 0.70), recall_at_spec70_ci=boot_r70,
                        v5_auc=float(roc_auc_score(g, p5)),
                        v5_recall_at_T40=op(p5, g, 0.40)[0], v5_spec_at_T40=op(p5, g, 0.40)[1],
                        delta_auc=d_mean, delta_auc_ci=d_ci, p_v8_better=p_win, bootstrap_B=B),
)
json.dump(res, open(f"{OUT}/report_v8_ci.json", "w"), indent=1, ensure_ascii=False)

print(json.dumps(res, indent=1, ensure_ascii=False))
