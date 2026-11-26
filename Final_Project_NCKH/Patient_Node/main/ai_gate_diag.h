// ai_gate_diag.h - Chan doan "vi sao gate/che do ra ket qua do" (03/11/2026).
// Tach ra header rieng vi PlatformIO ghep main.ino va tu sinh prototype o vi tri
// lam typedef bi chua dinh nghia khi build co -DAI_DEBUG_PROBES=1.
#ifndef AI_GATE_DIAG_H
#define AI_GATE_DIAG_H

#ifdef ARDUINO
#include <Arduino.h>
#else
#include <stdint.h>
#include <math.h>
#endif
#include "ai_config.h"

// ---- CHAN DOAN "gatewhy" (03/11/2026) --------------------------------------
// Vi sao can: ca "ho nhe -> bao WHEEZE 97%" khong the giai thich bang cach doc log cu
// (log chi co EV/CONF). Lenh nay in ra DUNG nhung con so ma may dung de ra quyet dinh:
//   - tin hieu that su co tieng khong (RMS khung to nhat / AI_Q_MIN_RMS)
//   - bao nhieu % khung 50ms co tieng tren nen (voice ratio) + khoang lang dai nhat
//   - trang thai gate (AI_Q_*) va 3 xac suat tho (truoc Platt)
//   - mel min/max -> tin hieu co bi "bet" dau vao khong (toan -80dB = im lang)
// KHONG chan gi: day thuan tuy la cong cu do, khong doi quyet dinh cua may.
// Can hieu biet: buffer dung la buffer vua thu o lan CHECK gan nhat (app_state.h),
// vi vay phai bam check xong roi moi go gatewhy, neu khong se doc buffer cu/rong.

// Tinh nhanh tren PCM16 vua thu: RMS tung khung 25ms, so khung "co tieng" so voi
// dinh (nguong -30dB duoi dinh), khoang lang lien tuc dai nhat, va RMS cua khung to nhat.
typedef struct {
    float rms_hot;     // RMS cua khung 25ms to nhat (so voi AI_Q_MIN_RMS)
    float voice_ratio; // ti le khung 25ms co tieng / tong so khung
    float gap_s;       // khoang lang lien tuc dai nhat (giay)
    int   n_frames;
    int   peak_abs;    // bien do dinh tuyet doi (LSB) quet toan bo mau
    int   clipped;     // so mau co |x| >= 32000
} ai_gate_diag_t;

static void ai_gate_diag(const int16_t *pcm, int n, ai_gate_diag_t *d) {
    const int F = AI_SAMPLE_RATE / 40;  // 25ms = 400 mau
    d->rms_hot = 0.0f; d->voice_ratio = 0.0f; d->gap_s = 0.0f;
    d->peak_abs = 0; d->clipped = 0;
    if (n < F) { d->n_frames = 0; return; }
    int nf = n / F;
    d->n_frames = nf;
    // rms[] tam thoi: cap phat tinh huong khong can - xet 2 vong (vong 1 tim dinh, vong 2 dem)
    float top = 0.0f;
    int i;
    for (i = 0; i < nf; i++) {
        double s = 0.0;
        const int16_t *p = pcm + (size_t)i * F;
        for (int k = 0; k < F; k++) {
            int a = p[k] < 0 ? -(int)p[k] : (int)p[k];
            if (a > d->peak_abs) d->peak_abs = a;
            if (a >= 32000) d->clipped++;
            double v = p[k];
            s += v * v;
        }
        float r = (float)sqrt(s / (double)F) / 32768.0f;
        if (r > top) top = r;
    }
    d->rms_hot = top;
    if (top <= 0.0f) return;
    const float thr = top * 0.0316f;  // -30 dB
    int voiced = 0, cur = 0, best = 0;
    for (i = 0; i < nf; i++) {
        double s = 0.0;
        const int16_t *p = pcm + (size_t)i * F;
        for (int k = 0; k < F; k++) { double v = p[k]; s += v * v; }
        float r = (float)sqrt(s / (double)F) / 32768.0f;
        if (r > thr) { voiced++; cur = 0; }
        else { cur++; if (cur > best) best = cur; }
    }
    d->voice_ratio = (float)voiced / (float)nf;
    d->gap_s = (float)best * (float)F / (float)AI_SAMPLE_RATE;
}

#endif  // AI_GATE_DIAG_H
