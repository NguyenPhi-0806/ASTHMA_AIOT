#ifndef AI_DSP_H
#define AI_DSP_H
// Do thoi gian tung cong doan DSP (chi tren ESP32; host-test la no-op).
#if defined(ARDUINO)
#include <Arduino.h>
#define AI_T0() micros()
#define AI_TP(tag, t) Serial.printf("[DSP] %s=%lums\n", tag, (micros() - (t)) / 1000UL)
#else
#define AI_T0() 0UL
#define AI_TP(tag, t) ((void)(t))
#endif// Chuoi DSP C++ mirror dsp_utils.py / notebook (functional equivalence, khong doi bit-exact):
// PCM16 80000 -> float -> peak-normalize -> Butterworth BP 100-2000Hz N=5 (SOS, DF-II-T)
// -> pre-emphasis 0.97 -> reflect-pad 512 -> Hann (periodic) 1024 / hop 625
// -> FFT -> Mel Slaney 64 (100-2000Hz, area-norm) -> dB ref=max top_db=80 -> mel[64][129].
// He so SOS tao boi tools/dsp_parity/gen_sos.py (stdlib-only, self-check -3.01dB @2 bien cat).
#include <math.h>
#include <string.h>
#include <stdint.h>
#include "ai_config.h"
#ifndef M_PI
#define M_PI 3.14159265358979323846
#endif

#define AI_SOS_SECTIONS 5
#define AI_FFT_N 1024
#define AI_FFT_BINS 513
#define AI_PAD 512

// b0 b1 b2 a0 a1 a2 (a0=1 chuan hoa). Gain da chuan hoa 0dB passband.
static const float AI_SOS[AI_SOS_SECTIONS][6] = {
    {0.30521314f, 0.0f, -0.30521314f, 1.0f, -1.41421356f,  0.43740897f},
    {0.30521314f, 0.0f, -0.30521314f, 1.0f, -1.97630681f,  0.97785523f},
    {0.30521314f, 0.0f, -0.30521314f, 1.0f, -1.18582510f,  0.66801213f},
    {0.30521314f, 0.0f, -0.30521314f, 1.0f, -1.93546095f,  0.93714828f},
    {0.30521314f, 0.0f, -0.30521314f, 1.0f, -0.96499274f,  0.31053903f},
};

typedef enum {
    AI_Q_OK = 0,
    AI_Q_TOO_QUIET = 1,
    AI_Q_CLIPPING = 2,
    // 03/11/2026: hai ma duoi day la MA CHAN DOAN, ai_quality_gate KHONG BAO GIO tra ve.
    // Do duoc tu su co "ho nhe -> WHEEZE 97%": 80 ban ghi board (normal/cough) deu co ti le
    // nang luong ngoai dai 100-2000Hz > -4 dB, con clip thieu dai tram (mic dien thoai) < -11 dB.
    // Tach duoc NGUON THU nhung khong phai "am ao wheeze", nen chan theo tieu chi nay se bo sot
    // ca that (da do: gate pho chan nham 30-90% ban ghi ho that). Giu ma de ghi log chan doan.
    AI_Q_RUMBLE = 3,  // ti le nang luong ngoai 100-2000Hz qua cao (thieu dai tho)
    AI_Q_NOISE = 4,   // pho gan phang (spectral flatness cao) = nhieu/im lang
    AI_Q_INACTIVE = 5 // khong co block hoat dong (mic ngat / tin hieu 0 / xung don le)
} ai_quality_t;

typedef struct {
    float rms_total;          // RMS toan cua so 5s
    float rms_hot;            // max RMS tren cua so 0.5s truot
    float peak;               // bien do tuyet doi max [0..1]
    uint32_t clipped_samples; // so mau co |x| >= AI_Q_CLIP_AMP
    float clip_ratio;         // ti le mau bi cat dinh
    uint32_t active_blocks;   // so block 256 mau co MAV >= AI_Q_BLOCK_MIN_MAV
    uint32_t total_blocks;    // tong so block 256 mau
    float active_ratio;       // ti le block hoat dong
} ai_quality_metrics_t;

static inline const char *ai_quality_name(ai_quality_t q) {
    switch (q) {
        case AI_Q_OK: return "OK";
        case AI_Q_TOO_QUIET: return "TOO_QUIET";
        case AI_Q_CLIPPING: return "CLIPPING";
        case AI_Q_INACTIVE: return "INACTIVE";
        case AI_Q_RUMBLE: return "RUMBLE";
        case AI_Q_NOISE: return "NOISE";
        default: return "UNKNOWN";
    }
}

// Cap phat bo nho: ESP32 dat buffer lon o PSRAM (float32 can ~1MB, SRAM 512KB
// khong du); host-test dung malloc thuong.
#if defined(ESP32) || defined(ARDUINO_ARCH_ESP32)
#include "esp_heap_caps.h"
#define AI_DSP_ALLOC(n) heap_caps_malloc((n), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT)
#else
#include <stdlib.h>
#define AI_DSP_ALLOC(n) malloc(n)
#endif

// Bo dem noi bo (goi ai_dsp_init() 1 lan khi boot).
static float *ai_mel_fb;   // 64*513 float = 131KB (PSRAM tren ESP32)
static float ai_hann[AI_FFT_N];
static float ai_fft_re[AI_FFT_N];
static float ai_fft_im[AI_FFT_N];
static float ai_sos_state[AI_SOS_SECTIONS][2];
static float *ai_sig_buf;  // 81024 float = 324KB (PSRAM tren ESP32)
static unsigned long ai_dbg_fft_us;  // cong don de bao cao (host-test khong dung)
static unsigned long ai_dbg_mel_us;

static inline float ai_hz_to_mel(float f) {
    const float f_sp = 200.0f / 3.0f;
    if (f < 1000.0f) return f / f_sp;
    const float logstep = logf(6.4f) / 27.0f;
    return 15.0f + logf(f / 1000.0f) / logstep;
}
static inline float ai_mel_to_hz(float m) {
    const float f_sp = 200.0f / 3.0f;
    if (m < 15.0f) return m * f_sp;
    const float logstep = logf(6.4f) / 27.0f;
    return 1000.0f * expf(logstep * (m - 15.0f));
}

static inline int ai_dsp_init(void) {
    int n;
    if (!ai_mel_fb)
        ai_mel_fb = (float *)AI_DSP_ALLOC(sizeof(float) * AI_N_MELS * AI_FFT_BINS);
    if (!ai_sig_buf)
        ai_sig_buf = (float *)AI_DSP_ALLOC(sizeof(float) * (AI_TOTAL_SAMPLES + 2 * AI_PAD));
    if (!ai_mel_fb || !ai_sig_buf) return 0;  // het bo nho (PSRAM chua bat?)
    for (n = 0; n < AI_FFT_N; n++)
        ai_hann[n] = 0.5f - 0.5f * cosf(2.0f * (float)M_PI * (float)n / (float)AI_FFT_N);
    float mel_pts[AI_N_MELS + 2];
    float m_lo = ai_hz_to_mel(AI_FILTER_LOW_CUT), m_hi = ai_hz_to_mel(AI_FILTER_HIGH_CUT);
    int i, k;
    for (i = 0; i < AI_N_MELS + 2; i++)
        mel_pts[i] = ai_mel_to_hz(m_lo + (m_hi - m_lo) * (float)i / (float)(AI_N_MELS + 1));
    // Don vi Hz cho ca tam filter (mel_pts) va query (f) — dung librosa (ramps tren Hz,
    // enorm Slaney 2/(f2-f0)). Ban cu query bang mel gay lech don vi -> filter rong.
    for (i = 0; i < AI_N_MELS; i++) {
        float enorm = 2.0f / (mel_pts[i + 2] - mel_pts[i]);
        float f0 = mel_pts[i], f1 = mel_pts[i + 1], f2 = mel_pts[i + 2];
        for (k = 0; k < AI_FFT_BINS; k++) {
            float f = (float)k * (float)AI_SAMPLE_RATE / (float)AI_FFT_N;
            float w = 0.0f;
            float lower = (f - f0) / (f1 - f0);
            float upper = (f2 - f) / (f2 - f1);
            if (lower > 0.0f && upper > 0.0f) w = (lower < upper ? lower : upper);
            ai_mel_fb[i * AI_FFT_BINS + k] = w * enorm;
        }
    }
    memset(ai_sos_state, 0, sizeof(ai_sos_state));
    return 1;
}

static inline void ai_sos_reset(void) { memset(ai_sos_state, 0, sizeof(ai_sos_state)); }

// Loc SOS Direct-Form II Transposed, inplace.
static inline void ai_sos_filter(float *x, int n) {
    int s, i;
    for (s = 0; s < AI_SOS_SECTIONS; s++) {
        float b0 = AI_SOS[s][0], b1 = AI_SOS[s][1], b2 = AI_SOS[s][2];
        float a1 = AI_SOS[s][4], a2 = AI_SOS[s][5];
        float d1 = ai_sos_state[s][0], d2 = ai_sos_state[s][1];
        for (i = 0; i < n; i++) {
            float in = x[i];
            float out = b0 * in + d1;
            d1 = b1 * in - a1 * out + d2;
            d2 = b2 * in - a2 * out;
            x[i] = out;
        }
        ai_sos_state[s][0] = d1;
        ai_sos_state[s][1] = d2;
    }
}

static inline void ai_peak_normalize(float *x, int n) {
    float peak = 1e-12f, v;
    int i;
    for (i = 0; i < n; i++) { v = fabsf(x[i]); if (v > peak) peak = v; }
    for (i = 0; i < n; i++) x[i] /= peak;
}

static inline void ai_pre_emphasis(float *x, int n, float coef) {
    int i;
    float prev = x[0];
    for (i = 1; i < n; i++) { float cur = x[i]; x[i] = cur - coef * prev; prev = cur; }
}

// Quality gate 3 nhanh truoc inference: PHAI do tren tin hieu GOC (truoc peak-normalize,
// vi normalize xoa thong tin muc am roi khuech dai nen phong thanh Wheeze ao).
// Nhanh 1 - CLIPPING: ti le mau |x| >= AI_Q_CLIP_AMP (32000/32768) > AI_Q_MAX_CLIP_RATIO (0.5%).
// Nhanh 2 - INACTIVE: ti le block 256 mau co MAV >= AI_Q_BLOCK_MIN_MAV (~20/32768) < AI_Q_MIN_ACTIVE_RATIO (1%).
// Nhanh 3 - TOO_QUIET (WEAK): co hoat dong nhung max RMS cua so 0.5s < AI_Q_MIN_RMS (0.006).
#ifndef AI_Q_MIN_RMS
#define AI_Q_MIN_RMS 0.006f  // fallback — canon: ai_config.h 0.006 (01/11/2026)
#endif
#ifndef AI_Q_CLIP_AMP
#define AI_Q_CLIP_AMP (32000.0f / 32768.0f)  // |pcm16| >= 32000
#endif
#ifndef AI_Q_MAX_CLIP_RATIO
#define AI_Q_MAX_CLIP_RATIO 0.005f  // 0.5% mau cham tran
#endif
#ifndef AI_Q_BLOCK_SAMPLES
#define AI_Q_BLOCK_SAMPLES 256  // 16ms @16kHz (312 block trong 5s)
#endif
#ifndef AI_Q_BLOCK_MIN_MAV
#define AI_Q_BLOCK_MIN_MAV (20.0f / 32768.0f)  // ~0.00061 (~20 LSB)
#endif
#ifndef AI_Q_MIN_ACTIVE_RATIO
#define AI_Q_MIN_ACTIVE_RATIO 0.01f  // it nhat 1% so block co tin hieu
#endif
#define AI_Q_HOT_WIN 8000  // 0.5s @16kHz: gate lay max RMS cua so hot, khong pha loang pre-trigger

static inline ai_quality_t ai_quality_gate_ex(const float *x, int n,
                                              ai_quality_metrics_t *out_m) {
    ai_quality_metrics_t m;
    memset(&m, 0, sizeof(m));
    if (!x || n <= 0) {
        if (out_m) *out_m = m;
        return AI_Q_INACTIVE;
    }

    double sum_all = 0.0;
    float peak = 0.0f;
    uint32_t clip = 0;
    for (int i = 0; i < n; i++) {
        float v = fabsf(x[i]);
        if (v > peak) peak = v;
        if (v >= AI_Q_CLIP_AMP) clip++;
        sum_all += (double)x[i] * (double)x[i];
    }
    m.rms_total = sqrtf((float)(sum_all / (double)n));
    m.peak = peak;
    m.clipped_samples = clip;
    m.clip_ratio = (float)clip / (float)n;

    // Dem block 256 mau hoat dong (MAV >= AI_Q_BLOCK_MIN_MAV).
    int blk_sz = AI_Q_BLOCK_SAMPLES;
    if (blk_sz > n) blk_sz = n;
    uint32_t total_blks = (uint32_t)(n / blk_sz);
    uint32_t active_blks = 0;
    for (uint32_t b = 0; b < total_blks; b++) {
        double mav = 0.0;
        const float *bp = x + (size_t)b * (size_t)blk_sz;
        for (int k = 0; k < blk_sz; k++) mav += (double)fabsf(bp[k]);
        if ((float)(mav / (double)blk_sz) >= AI_Q_BLOCK_MIN_MAV) active_blks++;
    }
    m.active_blocks = active_blks;
    m.total_blocks = total_blks;
    m.active_ratio = (total_blks > 0) ? ((float)active_blks / (float)total_blks) : 0.0f;

    // Max RMS tren cua so 0.5s truot (burst ngan giua nen im van qua gate).
    float best = 0.0f;
    int w = AI_Q_HOT_WIN;
    if (w > n) w = n;
    for (int off = 0; off + w <= n; off += w) {
        double sum = 0.0;
        for (int i = 0; i < w; i++) { double v = x[off + i]; sum += v * v; }
        float r = sqrtf((float)(sum / (double)w));
        if (r > best) best = r;
    }
    m.rms_hot = best;
    if (out_m) *out_m = m;

    if (m.clip_ratio > AI_Q_MAX_CLIP_RATIO) return AI_Q_CLIPPING;
    if (m.active_ratio < AI_Q_MIN_ACTIVE_RATIO) return AI_Q_INACTIVE;
    if (m.rms_hot < AI_Q_MIN_RMS) return AI_Q_TOO_QUIET;
    return AI_Q_OK;
}

static inline ai_quality_t ai_quality_gate(const float *x, int n) {
    return ai_quality_gate_ex(x, n, NULL);
}

// FFT radix-2 inplace (khong scale — scale tu triet tieu vi dB ref=max).
static inline void ai_fft(float *re, float *im, int n) {
    int i, j, k, m;
    for (i = 1, j = 0; i < n; i++) {
        int bit = n >> 1;
        for (; j & bit; bit >>= 1) j ^= bit;
        j ^= bit;
        if (i < j) {
            float t = re[i]; re[i] = re[j]; re[j] = t;
            t = im[i]; im[i] = im[j]; im[j] = t;
        }
    }
    for (m = 2; m <= n; m <<= 1) {
        float ang = -2.0f * (float)M_PI / (float)m;
        float wr = cosf(ang), wi = sinf(ang);
        for (k = 0; k < n; k += m) {
            float cwr = 1.0f, cwi = 0.0f;
            for (j = 0; j < m / 2; j++) {
                float tr = cwr * re[k + j + m / 2] - cwi * im[k + j + m / 2];
                float ti = cwr * im[k + j + m / 2] + cwi * re[k + j + m / 2];
                re[k + j + m / 2] = re[k + j] - tr;
                im[k + j + m / 2] = im[k + j] - ti;
                re[k + j] += tr;
                im[k + j] += ti;
                float nwr = cwr * wr - cwi * wi;
                cwi = cwr * wi + cwi * wr;
                cwr = nwr;
            }
        }
    }
}

// 1 frame -> 64 nang luong mel (chua dB).
static inline void ai_mel_frame(const float *sig_padded, int off, float *e64) {
    int i, k, m;
    for (i = 0; i < AI_FFT_N; i++) {
        ai_fft_re[i] = sig_padded[off + i] * ai_hann[i];
        ai_fft_im[i] = 0.0f;
    }
    unsigned long t = AI_T0();
    ai_fft(ai_fft_re, ai_fft_im, AI_FFT_N);
    ai_dbg_fft_us += AI_T0() - t;
    t = AI_T0();
    for (m = 0; m < AI_N_MELS; m++) {
        float e = 0.0f;
        for (k = 0; k < AI_FFT_BINS; k++) {
            float p = ai_fft_re[k] * ai_fft_re[k] + ai_fft_im[k] * ai_fft_im[k];
            e += p * ai_mel_fb[m * AI_FFT_BINS + k];
        }
        e64[m] = e;
    }
    ai_dbg_mel_us += AI_T0() - t;
}

// Full chain tu PCM16 80000 mau -> mel dB [64][129]. Tra ve quality + optional metrics.
static inline ai_quality_t ai_process_pcm16_ex(const int16_t *pcm,
                                               float mel[AI_N_MELS][129],
                                               ai_quality_metrics_t *out_m) {
    static float frame_e[AI_N_MELS];
    int i, f;
    if (!ai_sig_buf) {
        if (out_m) memset(out_m, 0, sizeof(*out_m));
        return AI_Q_INACTIVE;  // ai_dsp_init() chua chay/thieu bo nho
    }
    float *sig = ai_sig_buf;
    unsigned long t = AI_T0();
    for (i = 0; i < AI_TOTAL_SAMPLES; i++) sig[AI_PAD + i] = (float)pcm[i] / 32768.0f;
    for (i = 0; i < AI_PAD; i++) {  // pad ZEROS: librosa >=0.10 mac dinh pad_mode='constant'
        sig[i] = 0.0f;
        sig[AI_PAD + AI_TOTAL_SAMPLES + i] = 0.0f;
    }
    AI_TP("pcm+pad", t); t = AI_T0();
    float *body = sig + AI_PAD;
    ai_quality_t q = ai_quality_gate_ex(body, AI_TOTAL_SAMPLES, out_m);
    AI_TP("gate", t); t = AI_T0();
    if (q != AI_Q_OK) return q;  // shortcut: cua so quiet/inactive/clip bo DSP nang (~1-2s)
    ai_peak_normalize(body, AI_TOTAL_SAMPLES);
    ai_sos_reset();
    ai_sos_filter(body, AI_TOTAL_SAMPLES);
    // pad lai sau loc (bien dang bien doi nhe o ria)
    for (i = 0; i < AI_PAD; i++) {  // pad ZEROS (khop librosa pad_mode='constant')
        sig[i] = 0.0f;
        sig[AI_PAD + AI_TOTAL_SAMPLES + i] = 0.0f;
    }
    ai_pre_emphasis(body, AI_TOTAL_SAMPLES, AI_PRE_EMPHASIS_COEF);
    for (i = 0; i < AI_PAD; i++) {  // pad ZEROS (khop librosa pad_mode='constant')
        sig[i] = 0.0f;
        sig[AI_PAD + AI_TOTAL_SAMPLES + i] = 0.0f;
    }
    AI_TP("norm+sos+pre", t); t = AI_T0();
    float peak = 0.0f;
    for (f = 0; f < 129; f++) {
        ai_mel_frame(sig, f * AI_HOP_LENGTH, frame_e);
        for (i = 0; i < AI_N_MELS; i++) {
            if (frame_e[i] > peak) peak = frame_e[i];
            mel[i][f] = frame_e[i];
        }
    }
    AI_TP("mel129frames", t); t = AI_T0();
#if defined(ARDUINO)
    Serial.printf("[DSP]   trong mel: fft=%lums cum_mel=%lums\n",
                  ai_dbg_fft_us / 1000UL, ai_dbg_mel_us / 1000UL);
#endif
    ai_dbg_fft_us = ai_dbg_mel_us = 0;
    if (peak < 1e-10f) peak = 1e-10f;
    float ref_db = 10.0f * log10f(peak);
    // San -80dB phai la TUONG DOI (db ben duoi da tru ref_db) — dung
    // min_db = ref_db - 80 (absolute) la TRON THANG: voi ref_db > -10 thi san
    // relative tro thanh -66..0dB -> nhieu gia o vung im, lech librosa top_db=80.
    float min_db = -80.0f;
    for (f = 0; f < 129; f++)
        for (i = 0; i < AI_N_MELS; i++) {
            float e = mel[i][f];
            // Clamp TUONG DOI voi peak (khang scale, giong librosa): clamp tuyet
            // doi 1e-10 lam noise o vung im nam tren san -80dB -> bao nang luong
            // gia o cua so im lang (day la cho PARITY FAIL voi training pipeline).
            if (e < peak * 1e-10f) e = peak * 1e-10f;
            float db = 10.0f * log10f(e) - ref_db;
            if (db < min_db) db = min_db;
            mel[i][f] = db;
        }
    return q;
}

static inline ai_quality_t ai_process_pcm16(const int16_t *pcm, float mel[AI_N_MELS][129]) {
    return ai_process_pcm16_ex(pcm, mel, NULL);
}

// Chuan hoa mel ve [0,1] + quantize INT8 (dung scale/zero-point cua model hien tai).
static inline void ai_mel_to_int8(const float mel[AI_N_MELS][129],
                                  float gmin_db, float gmax_db,
                                  float in_scale, int in_zp, int8_t *out) {
    float range = gmax_db - gmin_db;
    int i, f;
    for (f = 0; f < 129; f++)
        for (i = 0; i < AI_N_MELS; i++) {
            float v = (mel[i][f] - gmin_db) / range;
            if (v < 0.0f) v = 0.0f;
            if (v > 1.0f) v = 1.0f;
            int q = (int)(v / in_scale + (float)in_zp + 0.5f);
            if (q < -128) q = -128;
            if (q > 127) q = 127;
            out[i * 129 + f] = (int8_t)q;  // layout [mel][frame] khop input (64,129,1)
        }
}
#endif
