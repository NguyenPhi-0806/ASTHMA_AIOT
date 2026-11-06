// Golden dump C++ thuc te cua ASTHMA_AIOT/firmware/main/ai_dsp.h (Project-ASTMHA-2.0).
// Bien dich tren HOST (khong Arduino, khong PSRAM) de so voi Python tung tang.
//
// Muc dich: xac dinh CHINH XAC tang nao lech giua DSP train (librosa) va DSP firmware.
// Moi tang ghi ra mot file .f32 (float32 LE, header = danh sach kich thuoc o stdout).
//
// Build:
//   cd tools/dsp_parity
//   gcc -O2 -std=c11 -I ../../Final_Project_NCKH/Patient_Node/main \
//       -I ../../Train_last/esp32_headers golden_dump.c -o golden_dump -lm
// Run:
//   ./golden_dump ../../replay_clips/<clip>.wav out_dir
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <stdint.h>
#include "ai_dsp.h"

static void write_f32(const char *dir, const char *name, const float *x, size_t n) {
    char buf[1024];
    snprintf(buf, sizeof(buf), "%s/%s.f32", dir, name);
    FILE *f = fopen(buf, "wb");
    if (!f) { perror(buf); exit(1); }
    fwrite(x, sizeof(float), n, f);
    fclose(f);
    printf("%s %zu\n", name, n);
}

// Doc WAV PCM16 mono 16 kHz (dung dinh dang replay_clips/).
static int16_t *read_wav16k_mono(const char *path, size_t *n_out) {
    FILE *f = fopen(path, "rb");
    if (!f) { perror(path); exit(1); }
    unsigned char hdr[44];
    if (fread(hdr, 1, 44, f) != 44) { fprintf(stderr, "wav too short\n"); exit(1); }
    if (memcmp(hdr, "RIFF", 4) || memcmp(hdr + 8, "WAVE", 4)) {
        fprintf(stderr, "not RIFF/WAVE\n"); exit(1);
    }
    unsigned ch = *(unsigned short *)(hdr + 22);
    unsigned sr = *(unsigned *)(hdr + 24);
    unsigned bits = *(unsigned short *)(hdr + 34);
    if (ch != 1 || sr != 16000 || bits != 16) {
        fprintf(stderr, "expect mono 16k 16bit, got ch=%u sr=%u bits=%u\n", ch, sr, bits);
        exit(1);
    }
    fseek(f, 0, SEEK_END);
    long sz = ftell(f);
    fseek(f, 44, SEEK_SET);
    size_t n = (size_t)((sz - 44) / 2);
    int16_t *buf = malloc(sizeof(int16_t) * AI_TOTAL_SAMPLES);
    size_t take = n < AI_TOTAL_SAMPLES ? n : AI_TOTAL_SAMPLES;
    if (fread(buf, 2, take, f) != take) { fprintf(stderr, "short read\n"); exit(1); }
    for (size_t i = take; i < AI_TOTAL_SAMPLES; i++) buf[i] = 0;  // fix_length
    fclose(f);
    *n_out = AI_TOTAL_SAMPLES;
    return buf;
}

int main(int argc, char **argv) {
    if (argc < 3) { fprintf(stderr, "usage: %s clip.wav out_dir\n", argv[0]); return 2; }
    if (!ai_dsp_init()) { fprintf(stderr, "ai_dsp_init failed\n"); return 1; }

    size_t n = 0;
    int16_t *pcm = read_wav16k_mono(argv[1], &n);

    // --- Tang 1: PCM -> float (truoc gate), do phan bo RMS ngay tren du lieu nay
    float *s1 = malloc(sizeof(float) * AI_TOTAL_SAMPLES);
    for (int i = 0; i < AI_TOTAL_SAMPLES; i++) s1[i] = (float)pcm[i] / 32768.0f;
    write_f32(argv[2], "s1_pcm_f32", s1, AI_TOTAL_SAMPLES);

    // --- Tang 2: peak-normalize
    float *s2 = malloc(sizeof(float) * AI_TOTAL_SAMPLES);
    memcpy(s2, s1, sizeof(float) * AI_TOTAL_SAMPLES);
    ai_peak_normalize(s2, AI_TOTAL_SAMPLES);
    write_f32(argv[2], "s2_peaknorm", s2, AI_TOTAL_SAMPLES);

    // --- Tang 3: bandpass SOS
    float *s3 = malloc(sizeof(float) * AI_TOTAL_SAMPLES);
    memcpy(s3, s2, sizeof(float) * AI_TOTAL_SAMPLES);
    ai_sos_reset();
    ai_sos_filter(s3, AI_TOTAL_SAMPLES);
    write_f32(argv[2], "s3_bandpass", s3, AI_TOTAL_SAMPLES);

    // --- Tang 4: pre-emphasis
    float *s4 = malloc(sizeof(float) * AI_TOTAL_SAMPLES);
    memcpy(s4, s3, sizeof(float) * AI_TOTAL_SAMPLES);
    ai_pre_emphasis(s4, AI_TOTAL_SAMPLES, AI_PRE_EMPHASIS_COEF);
    write_f32(argv[2], "s4_preemph", s4, AI_TOTAL_SAMPLES);

    // --- Tang 5: mel energy 64x129 (chua dB), dung dung bo dem pad cua firmware
    float (*e)[129] = malloc(sizeof(float) * AI_N_MELS * 129);
    // Bo dem khung: ban sao tin hieu da xu ly + nua cua so zero moi dau (center=True).
    float *sig = malloc(sizeof(float) * AI_FRAME_BUF_LEN);
    const int P = AI_FFT_N / 2;
    for (int i = 0; i < P; i++) sig[i] = 0.0f;
    memcpy(sig + P, s4, sizeof(float) * AI_TOTAL_SAMPLES);
    for (int i = 0; i < P; i++) sig[P + AI_TOTAL_SAMPLES + i] = 0.0f;
    float frame_e[AI_N_MELS];
    for (int f = 0; f < 129; f++) {
        ai_mel_frame(sig, f * AI_HOP_LENGTH, frame_e);
        for (int i = 0; i < AI_N_MELS; i++) e[i][f] = frame_e[i];
    }
    write_f32(argv[2], "s5_mel_energy", &e[0][0], (size_t)AI_N_MELS * 129);

    // --- Tang 6: dB (ref=max, san -80)
    float peak = 0.0f;
    for (int i = 0; i < AI_N_MELS * 129; i++) if (e[0][i] > peak) peak = e[0][i];
    if (peak < 1e-10f) peak = 1e-10f;
    float ref_db = 10.0f * log10f(peak);
    float *db = malloc(sizeof(float) * AI_N_MELS * 129);
    for (int i = 0; i < AI_N_MELS * 129; i++) {
        float v = e[0][i];
        if (v < peak * 1e-10f) v = peak * 1e-10f;
        float d = 10.0f * log10f(v) - ref_db;
        if (d < -80.0f) d = -80.0f;
        db[i] = d;
    }
    write_f32(argv[2], "s6_mel_db", db, (size_t)AI_N_MELS * 129);

    // --- Tang 7: chain THAT cua firmware (goi ai_process_pcm16 de doi chieu them)
    static float full_mel[AI_N_MELS][129];
    ai_quality_t q = ai_process_pcm16(pcm, full_mel);
    write_f32(argv[2], "s7_chain_db", &full_mel[0][0], (size_t)AI_N_MELS * 129);
    printf("quality %d\n", (int)q);
    return 0;
}
