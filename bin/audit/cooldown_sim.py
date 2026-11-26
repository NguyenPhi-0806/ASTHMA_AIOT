#!/usr/bin/env python3
"""Mo phong tac dong cua loi cooldown trong bin/replay_board.py (truoc 06/11/2026).

Moi clip mat ~6.5 s (phat 6 s + nghi 0.5 s). Firmware chan bao dong trong 30 s sau
mot WHEEZE (15 s sau SUSPECTED). Truoc khi sua, script khong doi -> neu mot clip ra
WHEEZE thi ~4 clip ke tiep bi ghi ev=NONE du mo hinh van co the phat hien.

Kich ban: mo hinh phat hien tat ca 40 clip wheeze (best case). Do "recall ghi duoc"
cua script cu vs moi.
"""
import json

ROOT = "/home/nht/Downloads/AI_Train"
N_CLIP, CLIP_S = 38, 6.5
COOLDOWN = {"WHEEZE": 30, "SUSPECTED_WHEEZE": 15}


def simulate(wait_after_alert):
    t = 0.0
    last_alert = -1e9
    blocked = 0
    recorded = 0
    for _ in range(N_CLIP):
        event = "WHEEZE"
        if t - last_alert < COOLDOWN["WHEEZE"]:
            blocked += 1
            recorded_event = "NONE"
        else:
            recorded += 1
            recorded_event = event
            last_alert = t
        if wait_after_alert and recorded_event == "WHEEZE":
            t += COOLDOWN["WHEEZE"] + 2
        t += CLIP_S
    return recorded, blocked


before = simulate(False)
after = simulate(True)
out = {"assumption": "moi clip deu la wheeze (best case), clip dai 6.5 s", "n_clip": N_CLIP,
       "before_fix": {"recorded_alerts": before[0], "suppressed_by_cooldown": before[1],
                      "recorded_recall": round(before[0] / N_CLIP, 4)},
       "after_fix": {"recorded_alerts": after[0], "suppressed_by_cooldown": after[1],
                     "recorded_recall": round(after[0] / N_CLIP, 4)},
       "note": "Truoc khi sua, co 38 clip thi 30 bi cooldown nuot (8 clip moi 30 s duoc ghi); sau khi sua khong clip nao bi nuot. Day la mo phong, KHONG phai do tren board."}
json.dump(out, open(ROOT + "/AUDIT_DELIVERABLES/evidence/cooldown_sim.json", "w"), indent=1)
print(json.dumps(out, indent=1))
