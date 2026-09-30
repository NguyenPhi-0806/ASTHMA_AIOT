"""Kiem tra chat luong file WAV thu tu ESP32: do dai, RMS, peak, ti le clipping,
noise floor (100 ms yen lang nhat), DC offset, va cac doan mat tin hieu.
Dung:  python3 check_wav.py dataset/room_breath_1/*.wav
"""
import array, math, sys, wave

def analyze(path):
    with wave.open(path) as w:
        sr, n = w.getframerate(), w.getnframes()
        a = array.array("h", w.readframes(n))
    if not a:
        print(f"{path}: RONG"); return
    blk = sr // 10
    rs = [math.sqrt(sum(x * x for x in a[i:i + blk]) / blk) for i in range(0, len(a) - blk, blk)]
    clip = sum(1 for x in a if x >= 32767 or x <= -32768) / len(a) * 100
    dc = sum(a) / len(a)
    flat = sum(1 for r in rs if r < 1)
    print(f"{path}\n  {len(a)/sr:.1f}s @ {sr}Hz | RMS {math.sqrt(sum(x*x for x in a)/len(a)):.0f}"
          f" | peak {max(abs(x) for x in a)} | clipping {clip:.3f}% | DC {dc:.0f}"
          f" | floor(100ms min RMS) {min(rs):.0f} | khoi gan-0: {flat}")
    if clip > 0.1: print("  !! CLIPPING: mic/gain bi bao hoa, khong dung de train")
    if min(rs) > 2000: print("  !! Noise floor rat cao: kiem tra day/nguon/kenh L-R cua INMP441")
    if flat > 5: print("  !! Nhieu khoi bang 0: mat mau hoac mic khong ra du lieu")

for p in sys.argv[1:]:
    analyze(p)
