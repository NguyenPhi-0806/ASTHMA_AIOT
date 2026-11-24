#ifndef APP_STATE_H
#define APP_STATE_H
// May trang thai Patient Node: IDLE / CHECK (thu 5s mot lan) / MONITOR (VAD lien tuc).
// Logic thuan (khong Arduino) de test host duoc.
// Nut SLEEP thuc chat la STOP logic (ve IDLE + tat mic), KHONG phai esp light/deep-sleep.
// Tu-STOP 30ph MONITOR khong event do main.ino dam nhiem (app_ctx_reset).
// CHECK chay 1 capture qua session 3 lan (vote dong nhat) de dung chung pipeline debounce.
// Bo dem check_buf (160KB) do main.ino cap trong PSRAM, header chi giu con tro.
#include <stdint.h>
#include <string.h>
#include "ai_vad.h"
#include "ai_infer.h"

// Nhan watchdog giua 3 lan infer lien tiep o CHECK (moi lan ~1-2.5s DSP+AI).
#if defined(ARDUINO)
#include <Arduino.h>
#define APP_YIELD() yield()
#else
#define APP_YIELD() ((void)0)
#endif

#define APP_DEBOUNCE_MS 50
// CHECK lay TRUNG VI 3 cua so 5s (khong vay cooldown, khong phu thuoc RNG):
//   truoc day chay lai cung 1 buffer 3 lan va day now_ms sang tuong lai.
//   Nhung cung 1 buffer -> 3 lan cho CUNG chinh xac 3 xac suat; ket qua lai bi
//   cooldown nuot neu lan 1 ra WHEEZE. Do thuc te: mot cua so "normal" dat 0.202
//   (vuot T_ALERT 0.1665) trong khi 25 cua so con lai chi 0.02-0.11 -> chup 1
//   cua so la co the trung dung cua so xau. Trung vi 3 cua so cat duoc loai nay.
#define APP_CHECK_WIN 3      // so cua so quyet dinh cho 1 lan CHECK
#define APP_CHECK_STEP   40000  // buoc truot giua 2 cua so = 2.5s (16000 mau/s)
// Tong mau phai GHI trong 1 lan CHECK: cua so cuoi ket thuc o 5s + 2*2.5s = 10s.
#define APP_CHECK_REC_SAMPLES (AI_TOTAL_SAMPLES + (APP_CHECK_WIN - 1) * APP_CHECK_STEP)

typedef enum {
    APP_IDLE = 0,
    APP_CHECK_REC = 1,
    APP_MONITOR = 2
} app_state_t;

typedef struct {
    bool check;
    bool monitor;
    bool sleep;
} app_buttons_t;

typedef struct {
    app_state_t state;
    uint32_t last_btn_ms;
    app_buttons_t prev_btn;       // de chi nhan canh len (chong giu nut lap lai)
    int check_fill;                 // so khoi 1600 mau da gop (CHECK)
    int16_t *check_buf;             // [APP_CHECK_REC_SAMPLES], PSRAM, main.ino cap
    int16_t *diag_buf;              // ban sao CUA SO DAU (5s) lan CHECK gan nhat (cho 'gatewhy')
    int diag_fill;                  // so mau da copy vao diag_buf (AI_TOTAL_SAMPLES = day)
    float mel[AI_N_MELS][129];      // scratch DSP dung chung
    float check_mel[AI_N_MELS][129];// scratch rieng cho CHECK (ai_session_run ghi de c->mel)
    ai_vad_t vad;
    ai_session_t session;
    ai_event_t last_event;
    int check_win_done;             // so cua so da phan tich xong (CHECK, de hien tien trinh)
} app_ctx_t;

static inline void app_ctx_init(app_ctx_t *c, int16_t *check_buf, int16_t *diag_buf) {
    memset(c, 0, sizeof(*c));
    c->state = APP_IDLE;
    c->check_buf = check_buf;
    c->diag_buf = diag_buf;
    c->diag_fill = 0;
    c->last_btn_ms = (uint32_t)0 - (uint32_t)APP_DEBOUNCE_MS;
    ai_session_init(&c->session);
    ai_vad_init(&c->vad, AI_VAD_THRESH);
    c->last_event = AI_EV_NONE;
}

// Restart session GIU cooldown (chong flap mode spam alert trong 30s).
static inline void app_session_restart(app_ctx_t *c) {
    unsigned long la = c->session.last_alert_ms;
    ai_session_init(&c->session);
    c->session.last_alert_ms = la;
}

static inline void app_ctx_reset(app_ctx_t *c) {
    unsigned long la = c->session.last_alert_ms;
    c->state = APP_IDLE;
    c->check_fill = 0;
    c->last_event = AI_EV_NONE;
    memset(&c->prev_btn, 0, sizeof(c->prev_btn));
    ai_session_init(&c->session);
    c->session.last_alert_ms = la;
    ai_decision_reset();
    ai_vad_init(&c->vad, AI_VAD_THRESH);
}

// Tra ve event hoan tat trong tick nay (AI_EV_NONE neu chua co).
// blk: khoi PCM16 1600 mau hoac NULL (tick chi xu ly nut).
// Nut la edge-trigger: giu nut khong lap lai.
static inline ai_event_t app_state_update(app_ctx_t *c, app_buttons_t b,
                                          const int16_t *blk, uint32_t now_ms) {
    app_buttons_t edge;
    edge.check = b.check && !c->prev_btn.check;
    edge.monitor = b.monitor && !c->prev_btn.monitor;
    edge.sleep = b.sleep && !c->prev_btn.sleep;
    c->prev_btn = b;
    if (edge.sleep) {
        app_ctx_reset(c);
        c->last_btn_ms = now_ms;
        return AI_EV_NONE;
    }
    bool accepted = (now_ms - c->last_btn_ms) >= (uint32_t)APP_DEBOUNCE_MS;
    if (accepted && (edge.check || edge.monitor)) c->last_btn_ms = now_ms;

    switch (c->state) {
    case APP_IDLE:
        if (accepted && edge.check) {
            c->state = APP_CHECK_REC;
            c->check_fill = 0;
            c->check_win_done = 0;
            app_session_restart(c);
            ai_decision_reset();
        } else if (accepted && edge.monitor) {
            c->state = APP_MONITOR;
            ai_vad_init(&c->vad, AI_VAD_THRESH);
            app_session_restart(c);
            ai_decision_reset();
        }
        return AI_EV_NONE;

    case APP_CHECK_REC:
        if (!c->check_buf) {  // PSRAM mat: bao loi thay vi treo
            c->state = APP_IDLE;
            c->check_fill = 0;
            c->session.last_quality = AI_Q_INACTIVE;
            memset(&c->session.last_qmetrics, 0, sizeof(c->session.last_qmetrics));
            c->last_event = AI_EV_BAD_AUDIO;
            return AI_EV_BAD_AUDIO;
        }
        if (accepted && edge.monitor) {
            c->state = APP_MONITOR;
            c->check_fill = 0;
            ai_vad_init(&c->vad, AI_VAD_THRESH);
            app_session_restart(c);
            ai_decision_reset();
            return AI_EV_NONE;
        }
        if (blk && c->check_buf) {
            memcpy(c->check_buf + c->check_fill * AI_VAD_BLOCK, blk,
                   (size_t)AI_VAD_BLOCK * sizeof(int16_t));
            c->check_fill++;
            // Sao luu CUA SO DAU sang diag_buf NGAY khi vua du 5s, vi cua so 0
            // van nam nguyen o dau check_buf nhung check_fill se bi reset ve 0
            // khi CHECK xong -> 'gatewhy' khong con biet buffer day hay chua.
            if (c->diag_buf && c->check_fill == (AI_TOTAL_SAMPLES / AI_VAD_BLOCK)) {
                memcpy(c->diag_buf, c->check_buf, (size_t)AI_TOTAL_SAMPLES * sizeof(int16_t));
                c->diag_fill = AI_TOTAL_SAMPLES;
            }
        }
        if (c->check_fill >= APP_CHECK_REC_SAMPLES / AI_VAD_BLOCK) {
            // CHECK = 3 cua so roi rac, MOI cua so chay DSP + model RIENG, roi lay
            // TRUNG VI. Khong dung lai ai_session_run cho ca buffer nua.
            //
            // Vi sao bo cach cu (3 lan tren cung 1 buffer):
            //   - cung 1 buffer -> cung 1 mel -> 3 lan cho y het nhau, khong phai
            //     "vote" gi; khac nhau chi la nhien. Da do thuc te: mot cua so
            //     normal dat 0.202 (vuot T_ALERT 0.1665) trong khi 25 cua so con lai
            //     chi 0.02-0.11 -> chup 1 cua so la co the trung dung cua so xau.
            //   - phai day s->now_ms sang tuong lai moi thoat cooldown -> sai lech
            //     dong ho, lan bao sau bi chan som.
            // Cach moi: 3 cua so khac nhau -> 3 xac suat that -> trung vi.
            // Nguong quyet dinh thuoc ve lop ung dung nay; ai_session_run giu
            // nguyen vai tro cua che do MONITOR lien tuc (cooldown + vote3).
            float pw[APP_CHECK_WIN];
            int n_win = 0;
            // Softmax THAT cua cua so cuoi cung phan tich duoc. Truoc 04/11/2026
            // vong lap chi lay tmp.last_prob[WHEEZE] roi bo tmp -> session chinh
            // khong bao gio duoc cap nhat softmax, nen NORMAL/COUGH van la 1/3
            // (gia tri khoi tao cua ai_session_init) -> OLED/MQTT hien 33%/33%.
            float last_sm[3] = {0.0f, 0.0f, 0.0f};
            bool have_sm = false;
            ai_quality_t last_fail_q = AI_Q_TOO_QUIET;
            ai_quality_metrics_t last_fail_m;
            memset(&last_fail_m, 0, sizeof(last_fail_m));
            for (int w = 0; w < APP_CHECK_WIN; w++) {
                // Cua so 5s lech nhau 2.5s: bat dau o mau 0, 40000, 80000
                // (= 0s, 2.5s, 5s).
                int start = w * APP_CHECK_STEP;
                ai_quality_metrics_t qm;
                ai_quality_t q = ai_process_pcm16_ex(c->check_buf + start, c->check_mel, &qm);
                if (q != AI_Q_OK) {
                    // Uu tien bao CLIPPING > TOO_QUIET > INACTIVE neu co nhieu cua so hong
                    if (last_fail_q != AI_Q_CLIPPING || q == AI_Q_CLIPPING) {
                        last_fail_q = q;
                        last_fail_m = qm;
                    }
                    continue;  // cua so hong (im lang/inactive/clip): bo, con cua so khac
                }
                ai_session_t tmp;
                ai_session_init(&tmp);
                (void)ai_session_run_mel(&tmp, c->check_mel);
                pw[n_win++] = tmp.last_prob[AI_CLASS_WHEEZE];
                c->session.last_quality = AI_Q_OK;
                c->session.last_qmetrics = qm;
                // Giu softmax cua cua so MOI NHAT (khong phai trung vi: trung vi
                // chi dung cho head wheeze — trung vi tung head thi tong 3 head
                // khong con bang 1 va se sai nghia xac suat).
                for (int k = 0; k < 3; k++) last_sm[k] = tmp.last_prob[k];
                have_sm = true;
                c->check_win_done = n_win;   // loop() dung so nay ve tien trinh
                APP_YIELD();
            }
            c->check_fill = 0;
            c->state = APP_IDLE;
            if (n_win == 0) {  // ca 3 cua so deu BAD_AUDIO
                c->session.last_quality = last_fail_q;
                c->session.last_qmetrics = last_fail_m;
                c->last_event = AI_EV_BAD_AUDIO;
                return AI_EV_BAD_AUDIO;
            }
            // Sap xep chen cho trung vi (toi da 3 phan tu, khong can qsort)
            for (int i = 1; i < n_win; i++) {
                float t = pw[i];
                int j = i - 1;
                while (j >= 0 && pw[j] > t) { pw[j + 1] = pw[j]; j--; }
                pw[j + 1] = t;
            }
            float med = pw[n_win / 2];
            // last_prob = softmax THAT cua cua so cuoi, chi thay head WHEEZE bang
            // med. NORMAL/COUGH la so model thuc su tinh ra, khong phai 1-med/0
            // (ban cu) cung khong phai 1/3 (ban 04/11 de mac dinh).
            if (have_sm) {
                c->session.last_prob[AI_CLASS_NORMAL] = last_sm[AI_CLASS_NORMAL];
                c->session.last_prob[AI_CLASS_COUGH]  = last_sm[AI_CLASS_COUGH];
            }
            c->session.last_prob[AI_CLASS_WHEEZE] = med;

            // CHECK bao theo TRUNG VI: 1 cua so bao nham khong du de bao dong.
            ai_event_t e;
            if (med >= AI_WHEEZE_T_CONFIRM)    e = AI_EV_WHEEZE;
            else if (med >= AI_WHEEZE_T_ALERT) e = AI_EV_SUSPECTED_WHEEZE;
            else                               e = AI_EV_NORMAL;
            c->last_event = e;
            return e;
        }
        return AI_EV_NONE;

    case APP_MONITOR:
    default:
        if (accepted && edge.check) {
            c->state = APP_CHECK_REC;
            c->check_fill = 0;
            app_session_restart(c);
            ai_decision_reset();
            return AI_EV_NONE;
        }
        if (blk && ai_vad_feed(&c->vad, blk) == 1) {
            c->session.now_ms = now_ms;
            ai_event_t e = ai_session_run(&c->session, c->vad.cap, c->mel);
            if (e != AI_EV_NONE) c->last_event = e;
            return e;
        }
        return AI_EV_NONE;
    }
}
#endif
