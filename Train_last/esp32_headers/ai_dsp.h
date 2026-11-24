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
#endif
// Chuoi DSP C++ mirror dsp_utils.py / notebook (functional equivalence):
// PCM16 80000 -> float -> peak-normalize -> Butterworth BP 100-2000Hz N=5 (SOS, DF-II-T)
// -> pre-emphasis 0.97 -> zero-pad 512 -> Hann (periodic) 1024 / hop 625
// -> Half-length Real-FFT (512-pt complex + precomputed twiddles) -> Sparse SRAM Mel Slaney 64
// -> dB ref=max top_db=80 -> mel[64][129].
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
#define AI_FFT_HALF 512
#define AI_FFT_BINS 513
#define AI_PAD 512
#define AI_MEL_SPARSE_MAX 1024  // 64 Slaney filters 100-2000Hz dung ~240 trong so khac 0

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
    AI_Q_RUMBLE = 3,
    AI_Q_NOISE = 4,
    AI_Q_INACTIVE = 5
} ai_quality_t;

typedef struct {
    float rms_total;
    float rms_hot;
    float peak;
    uint32_t clipped_samples;
    float clip_ratio;
    uint32_t active_blocks;
    uint32_t total_blocks;
    float active_ratio;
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

#if defined(ESP32) || defined(ARDUINO_ARCH_ESP32)
#include "esp_heap_caps.h"
#define AI_DSP_ALLOC(n) heap_caps_malloc((n), MALLOC_CAP_SPIRAM | MALLOC_CAP_8BIT)
#else
#include <stdlib.h>
#define AI_DSP_ALLOC(n) malloc(n)
#endif

// Bo dem noi bo (goi ai_dsp_init() 1 lan khi boot).
static float *ai_mel_fb;   // dense fallback (cho probe tools)
static float ai_hann[AI_FFT_N];
static float ai_fft_re[AI_FFT_N];
static float ai_fft_im[AI_FFT_N];
static float ai_sos_state[AI_SOS_SECTIONS][2];
static float *ai_sig_buf;  // 81024 float = 324KB (PSRAM tren ESP32)

// Bang tang toc RFFT-512 + Sparse Mel nam gon trong SRAM (~10KB, tranh doc PSRAM).
static uint16_t ai_bitrev512[AI_FFT_HALF];
static float ai_tw512_re[AI_FFT_HALF / 2];  // cos(-2*pi*j/512)
static float ai_tw512_im[AI_FFT_HALF / 2];  // sin(-2*pi*j/512)
static float ai_rfft_re[AI_FFT_HALF / 2];   // cos(-2*pi*k/1024) cho k=0..255
static float ai_rfft_im[AI_FFT_HALF / 2];   // sin(-2*pi*k/1024) cho k=0..255
static float ai_power_bins[AI_FFT_BINS];
static uint16_t ai_mel_lo[AI_N_MELS];
static uint16_t ai_mel_hi[AI_N_MELS];
static uint16_t ai_mel_off[AI_N_MELS];
static float ai_mel_w[AI_MEL_SPARSE_MAX];
static uint16_t ai_mel_max_bin;
static int ai_mel_sparse_ok;

static unsigned long ai_dbg_fft_us;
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
    if (!ai_mel_fb || !ai_sig_buf) return 0;

    for (n = 0; n < AI_FFT_N; n++)
        ai_hann[n] = 0.5f - 0.5f * cosf(2.0f * (float)M_PI * (float)n / (float)AI_FFT_N);

    // Precompute bit-reverse 9-bit (N=512) & twiddles trong SRAM
    for (n = 0; n < AI_FFT_HALF; n++) {
        uint16_t x = (uint16_t)n, r = 0;
        for (int b = 0; b < 9; b++) { r = (uint16_t)((r << 1) | (x & 1u)); x >>= 1; }
        ai_bitrev512[n] = r;
    }
    for (n = 0; n < AI_FFT_HALF / 2; n++) {
        float a512 = -2.0f * (float)M_PI * (float)n / (float)AI_FFT_HALF;
        ai_tw512_re[n] = cosf(a512);
        ai_tw512_im[n] = sinf(a512);
        float a1024 = -2.0f * (float)M_PI * (float)n / (float)AI_FFT_N;
        ai_rfft_re[n] = cosf(a1024);
        ai_rfft_im[n] = sinf(a1024);
    }

    float mel_pts[AI_N_MELS + 2];
    float m_lo = ai_hz_to_mel(AI_FILTER_LOW_CUT), m_hi = ai_hz_to_mel(AI_FILTER_HIGH_CUT);
    int i, k;
    for (i = 0; i < AI_N_MELS + 2; i++)
        mel_pts[i] = ai_mel_to_hz(m_lo + (m_hi - m_lo) * (float)i / (float)(AI_N_MELS + 1));

    uint16_t sp_pos = 0;
    ai_mel_max_bin = 0;
    ai_mel_sparse_ok = 1;
    for (i = 0; i < AI_N_MELS; i++) {
        float enorm = 2.0f / (mel_pts[i + 2] - mel_pts[i]);
        float f0 = mel_pts[i], f1 = mel_pts[i + 1], f2 = mel_pts[i + 2];
        int first_k = -1, last_k = -1;
        for (k = 0; k < AI_FFT_BINS; k++) {
            float f = (float)k * (float)AI_SAMPLE_RATE / (float)AI_FFT_N;
            float w = 0.0f;
            float lower = (f - f0) / (f1 - f0);
            float upper = (f2 - f) / (f2 - f1);
            if (lower > 0.0f && upper > 0.0f) w = (lower < upper ? lower : upper);
            float val = w * enorm;
            ai_mel_fb[i * AI_FFT_BINS + k] = val;
            if (val > 0.0f) {
                if (first_k < 0) first_k = k;
                last_k = k;
            }
        }
        if (first_k >= 0) {
            uint16_t span = (uint16_t)(last_k - first_k + 1);
            if ((int)sp_pos + (int)span <= AI_MEL_SPARSE_MAX) {
                ai_mel_lo[i] = (uint16_t)first_k;
                ai_mel_hi[i] = (uint16_t)last_k;
                ai_mel_off[i] = sp_pos;
                for (k = first_k; k <= last_k; k++)
                    ai_mel_w[sp_pos++] = ai_mel_fb[i * AI_FFT_BINS + k];
                if ((uint16_t)last_k > ai_mel_max_bin) ai_mel_max_bin = (uint16_t)last_k;
            } else {
                ai_mel_sparse_ok = 0;
            }
        } else {
            ai_mel_lo[i] = 1;
            ai_mel_hi[i] = 0;  // vong lap rong
            ai_mel_off[i] = sp_pos;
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
    float inv = 1.0f / peak;
    for (i = 0; i < n; i++) x[i] *= inv;
}

static inline void ai_pre_emphasis(float *x, int n, float coef) {
    int i;
    float prev = x[0];
    for (i = 1; i < n; i++) { float cur = x[i]; x[i] = cur - coef * prev; prev = cur; }
}

// Quality gate 3 nhanh truoc inference (do tren tin hieu GOC truoc peak-normalize).
#ifndef AI_Q_MIN_RMS
#define AI_Q_MIN_RMS 0.006f
#endif
#ifndef AI_Q_CLIP_AMP
#define AI_Q_CLIP_AMP (32000.0f / 32768.0f)
#endif
#ifndef AI_Q_MAX_CLIP_RATIO
#define AI_Q_MAX_CLIP_RATIO 0.005f
#endif
#ifndef AI_Q_BLOCK_SAMPLES
#define AI_Q_BLOCK_SAMPLES 256
#endif
#ifndef AI_Q_BLOCK_MIN_MAV
#define AI_Q_BLOCK_MIN_MAV (20.0f / 32768.0f)
#endif
#ifndef AI_Q_MIN_ACTIVE_RATIO
#define AI_Q_MIN_ACTIVE_RATIO 0.01f
#endif
#define AI_Q_HOT_WIN 8000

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

    int blk_sz = AI_Q_BLOCK_SAMPLES;
    if (blk_sz > n) blk_sz = n;
    uint32_t total_blks = (uint32_t)(n / blk_sz);
    uint32_t active_blks = 0;
    const float inv_blk = 1.0f / (float)blk_sz;
    for (uint32_t b = 0; b < total_blks; b++) {
        float mav = 0.0f;
        const float *bp = x + (size_t)b * (size_t)blk_sz;
        for (int k = 0; k < blk_sz; k++) mav += fabsf(bp[k]);
        if (mav * inv_blk >= AI_Q_BLOCK_MIN_MAV) active_blks++;
    }
    m.active_blocks = active_blks;
    m.total_blocks = total_blks;
    m.active_ratio = (total_blks > 0) ? ((float)active_blks / (float)total_blks) : 0.0f;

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

// FFT radix-2 tong quat (giu lai cho probe_fft.cpp).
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

// 512-pt complex FFT dung bang bitrev + twiddle trong SRAM (0 sinf/cosf runtime).
static inline void ai_fft512_fast(float *re, float *im) {
    int i, k, j, half, step;
    for (i = 0; i < AI_FFT_HALF; i++) {
        int r = ai_bitrev512[i];
        if (i < r) {
            float t = re[i]; re[i] = re[r]; re[r] = t;
            t = im[i]; im[i] = im[r]; im[r] = t;
        }
    }
    for (half = 1, step = AI_FFT_HALF / 2; half < AI_FFT_HALF; half <<= 1, step >>= 1) {
        int m = half << 1;
        for (k = 0; k < AI_FFT_HALF; k += m) {
            int tw_idx = 0;
            for (j = 0; j < half; j++, tw_idx += step) {
                float wr = ai_tw512_re[tw_idx];
                float wi = ai_tw512_im[tw_idx];
                int i0 = k + j;
                int i1 = i0 + half;
                float xr = re[i1], xi = im[i1];
                float tr = wr * xr - wi * xi;
                float ti = wr * xi + wi * xr;
                re[i1] = re[i0] - tr;
                im[i1] = im[i0] - ti;
                re[i0] += tr;
                im[i0] += ti;
            }
        }
    }
}

// 1 frame (1024 mau thuc) -> RFFT-512 + Sparse SRAM Mel -> 64 nang luong mel.
static inline void ai_mel_frame(const float *sig_padded, int off, float *e64) {
    int i, k, m;
    const float *src = sig_padded + off;
    // Pack real[0..1023] * hann vao complex[0..511]: z[i] = x[2i] + j*x[2i+1]
    for (i = 0; i < AI_FFT_HALF; i++) {
        int n2 = i << 1;
        ai_fft_re[i] = src[n2] * ai_hann[n2];
        ai_fft_im[i] = src[n2 + 1] * ai_hann[n2 + 1];
    }
    unsigned long t = AI_T0();
    ai_fft512_fast(ai_fft_re, ai_fft_im);

    // Unpack power |X[k]|^2 tu Z[0..511].
    // Chi can giai nen toi max_k = ai_mel_max_bin (thuong ~129 <= 255) khi sparse_ok.
    int max_k = ai_mel_sparse_ok ? (int)ai_mel_max_bin : (AI_FFT_BINS - 1);
    float x0 = ai_fft_re[0] + ai_fft_im[0];
    ai_power_bins[0] = x0 * x0;
    if (max_k >= AI_FFT_HALF) {
        float xh = ai_fft_re[0] - ai_fft_im[0];
        ai_power_bins[AI_FFT_HALF] = xh * xh;
    }
    int lim = (max_k < AI_FFT_HALF / 2) ? max_k : (AI_FFT_HALF / 2 - 1);
    for (k = 1; k <= lim; k++) {
        int mk = AI_FFT_HALF - k;
        float a = ai_fft_re[k], b = ai_fft_im[k];
        float c = ai_fft_re[mk], d = ai_fft_im[mk];
        float er = 0.5f * (a + c);
        float ei = 0.5f * (b - d);
        float or_ = 0.5f * (b + d);
        float oi = 0.5f * (c - a);
        float wr = ai_rfft_re[k], wi = ai_rfft_im[k];
        float wor = wr * or_ - wi * oi;
        float woi = wr * oi + wi * or_;
        float xr1 = er + wor, xi1 = ei + woi;
        ai_power_bins[k] = xr1 * xr1 + xi1 * xi1;
        if (mk <= max_k) {
            float xr2 = er - wor, xi2 = woi - ei;
            ai_power_bins[mk] = xr2 * xr2 + xi2 * xi2;
        }
    }
    if (max_k >= AI_FFT_HALF / 2) {
        float rq = ai_fft_re[AI_FFT_HALF / 2];
        float iq = ai_fft_im[AI_FFT_HALF / 2];
        ai_power_bins[AI_FFT_HALF / 2] = rq * rq + iq * iq;
    }
    ai_dbg_fft_us += AI_T0() - t;

    t = AI_T0();
    if (ai_mel_sparse_ok) {
        for (m = 0; m < AI_N_MELS; m++) {
            float e = 0.0f;
            const float *wp = ai_mel_w + ai_mel_off[m];
            int lo = (int)ai_mel_lo[m], hi = (int)ai_mel_hi[m];
            for (k = lo; k <= hi; k++) e += ai_power_bins[k] * (*wp++);
            e64[m] = e;
        }
    } else {
        for (m = 0; m < AI_N_MELS; m++) {
            float e = 0.0f;
            const float *row = ai_mel_fb + m * AI_FFT_BINS;
            for (k = 0; k < AI_FFT_BINS; k++) e += ai_power_bins[k] * row[k];
            e64[m] = e;
        }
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
        return AI_Q_INACTIVE;
    }
    float *sig = ai_sig_buf;
    unsigned long t = AI_T0();
    const float inv_32768 = 1.0f / 32768.0f;
    for (i = 0; i < AI_TOTAL_SAMPLES; i++) sig[AI_PAD + i] = (float)pcm[i] * inv_32768;
    memset(sig, 0, sizeof(float) * AI_PAD);
    memset(sig + AI_PAD + AI_TOTAL_SAMPLES, 0, sizeof(float) * AI_PAD);
    AI_TP("pcm+pad", t); t = AI_T0();
    float *body = sig + AI_PAD;
    ai_quality_t q = ai_quality_gate_ex(body, AI_TOTAL_SAMPLES, out_m);
    AI_TP("gate", t); t = AI_T0();
    if (q != AI_Q_OK) return q;
    ai_peak_normalize(body, AI_TOTAL_SAMPLES);
    ai_sos_reset();
    ai_sos_filter(body, AI_TOTAL_SAMPLES);
    ai_pre_emphasis(body, AI_TOTAL_SAMPLES, AI_PRE_EMPHASIS_COEF);
    memset(sig, 0, sizeof(float) * AI_PAD);
    memset(sig + AI_PAD + AI_TOTAL_SAMPLES, 0, sizeof(float) * AI_PAD);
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
    Serial.printf("[DSP]   trong mel: rfft=%lums sparse_mel=%lums\n",
                  ai_dbg_fft_us / 1000UL, ai_dbg_mel_us / 1000UL);
#endif
    ai_dbg_fft_us = ai_dbg_mel_us = 0;
    if (peak < 1e-10f) peak = 1e-10f;
    float ref_db = 10.0f * log10f(peak);
    float floor_e = peak * 1e-10f;
    float min_db = -80.0f;
    for (f = 0; f < 129; f++)
        for (i = 0; i < AI_N_MELS; i++) {
            float e = mel[i][f];
            if (e < floor_e) e = floor_e;
            float db = 10.0f * log10f(e) - ref_db;
            if (db < min_db) db = min_db;
            mel[i][f] = db;
        }
    return q;
}

static inline ai_quality_t ai_process_pcm16(const int16_t *pcm, float mel[AI_N_MELS][129]) {
    return ai_process_pcm16_ex(pcm, mel, NULL);
}

static inline void ai_mel_to_int8(const float mel[AI_N_MELS][129],
                                  float gmin_db, float gmax_db,
                                  float in_scale, int in_zp, int8_t *out) {
    float inv_range = 1.0f / (gmax_db - gmin_db);
    float inv_scale = 1.0f / in_scale;
    int i, f;
    for (f = 0; f < 129; f++)
        for (i = 0; i < AI_N_MELS; i++) {
            float v = (mel[i][f] - gmin_db) * inv_range;
            if (v < 0.0f) v = 0.0f;
            if (v > 1.0f) v = 1.0f;
            int q = (int)(v * inv_scale + (float)in_zp + 0.5f);
            if (q < -128) q = -128;
            if (q > 127) q = 127;
            out[i * 129 + f] = (int8_t)q;
        }
}
#endif
