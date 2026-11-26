"""So sanh DSP Python (train) va C++ (firmware) THEO TUNG TANG.

Doc file .f32 do ./golden_dump sinh ra va tai lap dung tung tang bang Python,
in bang sai khac (mean |diff|, max |diff|, corr) cho moi tang.

Chay:
    cd tools/dsp_parity
    ./golden_dump <clip.wav> /tmp/gold
    python compare.py <clip.wav> /tmp/gold
"""
import sys
import numpy as np
import librosa
from scipy.signal import butter, sosfilt

SR = 16000
NS = 80000
LOW, HIGH, ORDER, PRE = 100.0, 2000.0, 5, 0.97
N_MELS, N_FFT, HOP, TOP_DB = 64, 1024, 625, 80.0


def load_f32(d, name, shape=None):
    a = np.fromfile(f"{d}/{name}.f32", dtype="<f4")
    return a.reshape(shape) if shape else a


def mel_filterbank_cpp():
    """Sinh lai filterbank mel y het ai_dsp_init() cua firmware (Slaney, enorm 2/(f2-f0))."""
    f_sp = 200.0 / 3.0
    logstep = np.log(6.4) / 27.0

    def hz2mel(f):
        return f / f_sp if f < 1000.0 else 15.0 + np.log(f / 1000.0) / logstep

    def mel2hz(m):
        return m * f_sp if m < 15.0 else 1000.0 * np.exp(logstep * (m - 15.0))

    m_lo, m_hi = hz2mel(LOW), hz2mel(HIGH)
    pts = np.array([mel2hz(m_lo + (m_hi - m_lo) * i / (N_MELS + 1)) for i in range(N_MELS + 2)])
    nb = N_FFT // 2 + 1
    fb = np.zeros((N_MELS, nb))
    freqs = np.arange(nb) * SR / N_FFT
    for i in range(N_MELS):
        enorm = 2.0 / (pts[i + 2] - pts[i])
        f0, f1, f2 = pts[i], pts[i + 1], pts[i + 2]
        lo = (freqs - f0) / (f1 - f0)
        up = (f2 - freqs) / (f2 - f1)
        wgt = np.where((lo > 0) & (up > 0), np.minimum(lo, up), 0.0)
        fb[i] = wgt * enorm
    return fb


def load_pcm16(path):
    import soundfile as sf
    y, sr = sf.read(path, dtype="int16", always_2d=False)
    assert sr == SR, sr
    y = np.asarray(y, dtype=np.int16)
    if len(y) < NS:
        y = np.pad(y, (0, NS - len(y)))
    return y[:NS]


def main():
    wav, gdir = sys.argv[1], sys.argv[2]
    pcm = load_pcm16(wav)
    rows = []

    def cmp(tag, py, cpp):
        py = np.asarray(py, np.float64).ravel()
        cpp = np.asarray(cpp, np.float64).ravel()
        d = np.abs(py - cpp)
            # rel CHI tinh tren mau co nang luong that: chia cho 1e-12 o vung im gay 1e7 vo nghia.
        mask = np.abs(py) > (np.max(np.abs(py)) * 1e-6)
        rel = float((d[mask] / np.abs(py[mask])).mean()) if mask.any() else float("nan")
        corr = np.corrcoef(py, cpp)[0, 1] if py.std() > 0 and cpp.std() > 0 else float("nan")
        rows.append((tag, py.size, d.mean(), d.max(), rel, corr, float(mask.mean())))

    # --- T1 PCM -> float
    s1 = pcm.astype(np.float32) / 32768.0
    cmp("T1 pcm_to_float", s1, load_f32(gdir, "s1_pcm_f32"))

    # --- T2 peak normalize  (= librosa.util.normalize vi chia cho max |x|)
    s2 = librosa.util.normalize(s1)
    cmp("T2 peak_normalize", s2, load_f32(gdir, "s2_peaknorm"))

    # --- T3 bandpass
    sos = butter(ORDER, [LOW / (SR / 2), HIGH / (SR / 2)], btype="band", output="sos")
    s3 = sosfilt(sos, s2)
    cmp("T3 bandpass", s3, load_f32(gdir, "s3_bandpass"))

    # --- T4 pre-emphasis
    s4 = np.append(s3[0], s3[1:] - PRE * s3[:-1])
    cmp("T4 pre_emphasis", s4, load_f32(gdir, "s4_preemph"))

    # --- T5 mel energy (power, chua dB) tren tin hieu da pad zeros 512 o 2 dau
    # Dung lai DUNG cac buoc so cua C++ (FFT rfft + cong thuc bancong thuc), vi
    # librosa.stft/librosa.filters.mel khac o muc float32 (~1e-6) va dung padding
    # khac (center=True pad_mode='reflect' mac dinh) -> khong dung de cham diem parity.
    sig = np.concatenate([np.zeros(512, np.float64), s4, np.zeros(512, np.float64)])
    w = librosa.filters.get_window("hann", N_FFT, fftbins=True).astype(np.float64)
    P = np.zeros((N_FFT // 2 + 1, 129))
    for f in range(129):
        seg = sig[f * HOP:f * HOP + N_FFT]
        P[:, f] = np.abs(np.fft.rfft(seg * w)) ** 2
    fb = mel_filterbank_cpp()
    E_py = fb @ P
    E_cpp = load_f32(gdir, "s5_mel_energy", (N_MELS, 129))
    # Khung nao chua phu tin hieu (cuoi file/clip ngan) co the bang 0 o mot ben ma khong
    # phai loi DSP -> chi so sanh khung CO nang luong o CA HAI ben, va bao so khung bo.
    live = (E_py.max(axis=0) > 0) & (E_cpp.max(axis=0) > 0)
    n_drop = int((~live).sum())
    cmp("T5 mel_energy", E_py[:, live], E_cpp[:, live])
    if n_drop:
        print(f"[info] bo {n_drop} khung khong co nang luong o mot ben: {np.where(~live)[0].tolist()}")

    # --- T6 dB ref=max, san -80
    peak = np.max(E_py)
    db_py = 10 * np.log10(np.maximum(E_py, peak * 1e-10)) - 10 * np.log10(peak)
    db_py = np.maximum(db_py, -TOP_DB)
    db_cpp = load_f32(gdir, "s6_mel_db", (N_MELS, 129))
    cmp("T6 mel_db", db_py[:, live], db_cpp[:, live])

    # --- T7 chain THAT cua firmware (co the khac T1..T6 neu quality gate)
    cmp("T7 chain_vs_py", db_py[:, live], load_f32(gdir, "s7_chain_db", (N_MELS, 129))[:, live])

    print(f"{'tang':22s} {'n':>7s} {'mean|d|':>10s} {'max|d|':>10s} {'rel':>10s} {'corr':>8s} {'fill':>6s}")
    for tag, n, m, mx, rel, corr, fill in rows:
        print(f"{tag:22s} {n:7d} {m:10.3e} {mx:10.3e} {rel:10.3e} {corr:8.5f} {fill:6.3f}")

    # Chan doan thuong gap: thieu binh phuong (|X| thay vi |X|^2)
    ratio = np.median(np.sqrt(np.maximum(E_cpp, 1e-30)) / np.maximum(np.sqrt(E_py), 1e-30))
    print(f"\n[chan doan] median sqrt(E_cpp)/sqrt(E_py) = {ratio:.5f}"
          "  (≈1.0 = cung |X|;  ≈ |X|/1 = C++ thieu binh phuong)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
