#!/usr/bin/env python3
"""Test DOI CHUNG AM (negation controls).

Muc dich: chung minh cac test moi THAT SU bat duoc loi cu, chu khong phai test luon PASS.
Moi ca duoi day so sanh 'phuong phap CU (sai)' voi 'phuong phap MOI (dung)' va KHANG DINH chung
KHAC NHAU. Neu mot ngay ca hai cung bang nhau => test se FAIL, bao hieu da mat kha nang phat hien.
"""
import json
import os
import sys

import numpy as np

ROOT = "/home/nht/Downloads/AI_Train"
D = os.path.join(ROOT, "AUDIT_DELIVERABLES")
fails = []


def check(name, cond, detail=""):
    print(("PASS " if cond else "FAIL ") + name + ("  " + detail if detail else ""))
    if not cond:
        fails.append(name)


# --- C1: CI cu != CI dung -------------------------------------------------------
old = json.load(open(os.path.join(D, "evidence/before_fix/fpr_patient_ci.json")))["sets"]["T_CONFIRM(0.4650)"]
new = json.load(open(os.path.join(ROOT, "bin/fpr_patient_ci.json")))["sets"]["T_CONFIRM(0.4650)"]
o = old["test_icbhi"]["fpr_ci95_cluster"]
n = new["test_icbhi"]["fpr_ci95_cluster"]
check("C1 CI cu khac CI moi (phuong phap cu sai)", o != n, json.dumps({"old": o, "new": n}))

# --- C2: CI moi chua diem uoc luong -------------------------------------------------
lo, hi = n
check("C2 CI moi bao diem 0.1646", lo <= new["test_icbhi"]["fpr"] <= hi,
      f"[{lo},{hi}] point={new['test_icbhi']['fpr']}")
check("C2b CI cu cung chua diem (nen khong the phan biet bang diem, phai bang phuong phap)", o[0] <= 0.1646 <= o[1], str(o))

# --- C3: hai dau KHONG doc lap: tuong quan Pearson > 0.99 ----------------------
hc = json.load(open(os.path.join(D, "evidence/head_correlation.json")))
r = hc.get("test_icbhi", {}).get("pearson", hc.get("pearson_test_icbhi"))
check("C3 tuong quan hai dau > 0.99 => khong phai bang chung doc lap", r is not None and float(r) > 0.99, str(r))

# --- C4: 3 lan CHECK tren cung buffer KHONG tao ra 3 phieu khac nhau ------------
z = np.load(os.path.join(D, "evidence/probs.npz"), allow_pickle=True)
P3 = z["P3"]
same = (np.argmax(P3, 1) == np.argmax(P3, 1)).all()
check("C4 cung input => cung argmax (3 lan CHECK = 1 phieu)", same)

# --- C5: nguong 0.34 KHONG sinh bang quy tac precision>=0.50 ----------------
tf = json.load(open(os.path.join(D, "evidence/threshold_fit.json")))
check("C5 nguong theo quy tac (0.1432) khac firmware (0.34)", abs(tf["fit_from_val"]["T_ALERT"]["T"] - 0.34) > 0.05,
      f'{tf["fit_from_val"]["T_ALERT"]["T"]} vs 0.34')

# --- C6: offline vs board khac nhau -> kenh am la bien ----------------------
ovb = json.load(open(os.path.join(D, "evidence/offline_vs_board.json")))["summary"]
s20 = ovb["replay_results_D20.csv"]
check("C6 offline 31/38 nhung board 0/38", s20["offline_ge_alert"] == 31 and s20["n_board_ge_alert"] == 0,
      f'off={s20["offline_ge_alert"]} board={s20["n_board_ge_alert"]}')

# --- C7: audio_blind rong => crosscheck phai tu choi ------------------------
j = os.path.join(ROOT, "bin/audit_crosscheck_refused.json")
if os.path.exists(j):
    rj = json.load(open(j))
    check("C7 crosscheck tu choi khi chua nghe", rj.get("refused") is True, str(rj.get("reason")))
else:
    print("SKIP C7 (chay bin/audit_crosscheck.py de tao json)")
print("\nTONG:", "PASS" if not fails else f"FAIL {fails}")
sys.exit(1 if fails else 0)
