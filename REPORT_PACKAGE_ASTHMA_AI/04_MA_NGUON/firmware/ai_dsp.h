#ifndef AI_DSP_H
#define AI_DSP_H
// Do thoi gian tung cong doan DSP (chi tren ESP32; host-test la no-op).
#if defined(ARDUINO)
#include <Arduino.h>
#define AI_T0() micros()
#define AI_TP(tag, t) Serial.printf("[DSP] %s=%lums\n", tag, (micros() - (t)) / 1000UL)
#else
#define AI_T0() 0UL
#define AI_TP(tag, t) ((void)0)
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
#define AI_FRAME_BUF_LEN (AI_TOTAL_SAMPLES + AI_N_FFT)  // 80000+1024: mel co 2 dau zero nua cua so (center=True)
#define AI_PAD 0  /* PARITY FIX 06/11/2026: truoc day 512.
                   * Duong DSP train (tools/train_v9_clean.py -> dsp_utils.mel) KHONG pad: librosa
                   * melspectrogram mac dinh center=True + pad_mode='constant' = nua cua so (512) moi dau.
                   * Pad 512 CU that ra la center=True NHUNG offset 0 = center=False.
                   * Ket qua do duoc (tools/dsp_parity): 12 khung dau = 0 nang luong trong 129 khung
                   * -> 9.3% cua so vao model la im lang gia -> lech phan bo train/serve.
                   * AI_PAD=0 va khung f lay tai (f*AI_HOP_LENGTH - AI_FFT_N/2) = center=True, hop dung 625.
                   */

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
    AI_Q_CLIPPING = 2
} ai_quality_t;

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
static float *ai_frame_buf;  // 81024 float = 324KB: ban sao da xu ly + 2 dau zero (khung center=True)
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
    if (!ai_frame_buf)
        ai_frame_buf = (float *)AI_DSP_ALLOC(sizeof(float) * AI_FRAME_BUF_LEN);
    if (!ai_mel_fb || !ai_sig_buf || !ai_frame_buf) return 0;  // het bo nho (PSRAM chua bat?)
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

// Quality gate truoc inference: PHAl do tren tin hieu GOC (truoc peak-normalize,
// vi normalize xoa thong tin muc am roi khuech dai nen phong thanh Wheeze ao).
// Hieu chuan tu phong that (INMP441, 10/2026): nen RMS ~0.01, burst ho 0.14-0.25.
// Nguong RMS 0.03: giu burst/hoi tho ro, bo cua so im lang. Hieu chinh lai (x3 RMS nen)
// khi doi phong/mic. Trong luong MONITOR, VAD da chon su kien to truoc gate.
#ifndef AI_Q_MIN_RMS
#define AI_Q_MIN_RMS 0.006f  // fallback — canon: ai_config.h 0.006 (01/11/2026)
#endif
#define AI_Q_HOT_WIN 8000  // 0.5s @16kHz: gate lay max RMS cua so hot, khong phaloang pre-trigger
static inline ai_quality_t ai_quality_gate(const float *x, int n) {
    double peak = 0.0;
    int clip = 0, i;
    for (i = 0; i < n; i++) {
        float v = fabsf(x[i]);
        if ((double)v > peak) peak = v;
        if (v >= 0.99f) clip++;
    }
    if ((float)clip / (float)n > 0.005f) return AI_Q_CLIPPING;
    // Max RMS tren cua so 0.5s truot (burst ngan giua nen im van qua gate).
    float best = 0.0f;
    int w = AI_Q_HOT_WIN;
    if (w > n) w = n;
    for (int off = 0; off + w <= n; off += w) {
        double sum = 0.0;
        for (i = 0; i < w; i++) { double v = x[off + i]; sum += v * v; }
        float r = sqrtf((float)(sum / (double)w));
        if (r > best) best = r;
    }
    if (best < AI_Q_MIN_RMS) return AI_Q_TOO_QUIET;
    return AI_Q_OK;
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

// Full chain tu PCM16 80000 mau -> mel dB [64][129]. Tra ve quality (van ghi mel de debug).
// 06/11/2026: nho ma loi cua lan ai_process_pcm16 gan nhat, de main.ino in ra [Q] CODE=n
// thay vi chi BAD_AUDIO chung chung (khong biet la TOO_QUIET hay CLIPPING).
static int ai_last_quality = 0;
static inline ai_quality_t ai_process_pcm16(const int16_t *pcm, float mel[AI_N_MELS][129]) {
    static float frame_e[AI_N_MELS];
    int i, f;
    if (!ai_sig_buf) return AI_Q_TOO_QUIET;  // ai_dsp_init() chua chay/thieu bo nho
    float *sig = ai_sig_buf;
    unsigned long t = AI_T0();
    for (i = 0; i < AI_TOTAL_SAMPLES; i++) sig[AI_PAD + i] = (float)pcm[i] / 32768.0f;
    for (i = 0; i < AI_PAD; i++) {  // pad ZEROS: librosa >=0.10 mac dinh pad_mode='constant'
        sig[i] = 0.0f;
        sig[AI_PAD + AI_TOTAL_SAMPLES + i] = 0.0f;
    }
    AI_TP("pcm+pad", t); t = AI_T0();
    float *body = sig + AI_PAD;
    ai_quality_t q = ai_quality_gate(body, AI_TOTAL_SAMPLES);
    AI_TP("gate", t); t = AI_T0();
    if (q != AI_Q_OK) { ai_last_quality = (int)q; return q; }  // shortcut: cua so quiet/clip bo DSP nang (~1-2s) trong MONITOR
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
    // FIX PARITY 06/11/2026: hop 625 KHONG chia het cho AI_PAD(=AI_FFT_N/2=512) nen phai chep
    // toan bo tin hieu da xu ly vao vung nho ring co 2 dau zero, roi moi cat khung.
    // Truoc day khung 0 bat dau tai 0 voi AI_PAD=512 thi khung 0..11 BI CAT CUT = 0 nang luong.
    if (!ai_frame_buf) { ai_last_quality = (int)AI_Q_TOO_QUIET; return AI_Q_TOO_QUIET; }
    {
        const int P = AI_FFT_N / 2;
        for (i = 0; i < AI_TOTAL_SAMPLES; i++) ai_frame_buf[P + i] = body[i];
        for (i = 0; i < P; i++) { ai_frame_buf[i] = 0.0f; ai_frame_buf[P + AI_TOTAL_SAMPLES + i] = 0.0f; }
    }
    float peak = 0.0f;
    for (f = 0; f < 129; f++) {
        ai_mel_frame(ai_frame_buf, f * AI_HOP_LENGTH, frame_e);  /* center=True, hop 625 */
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
