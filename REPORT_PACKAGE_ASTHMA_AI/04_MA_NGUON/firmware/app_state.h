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
#define APP_CHECK_BLOCKS (AI_TOTAL_SAMPLES / AI_VAD_BLOCK)  // 50 khoi x 1600 mau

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
    int16_t *check_buf;             // [AI_TOTAL_SAMPLES], PSRAM, main.ino cap
    // 06/11/2026: con tro toi buffer PCM ma lan ai_session_run() GAN NHAT da dung
    // (check_buf khi CHECK, vad.cap khi MONITOR). Lenh "dump" phai xuat buffer NAY,
    // truoc day luon xuat vad.cap -> sau 1 lan CHECK, dump tra ve buffer VAD rong
    // (toan 0) va khong doi chieu duoc.
    const int16_t *last_pcm;
    float mel[AI_N_MELS][129];      // scratch DSP dung chung
    ai_vad_t vad;
    ai_session_t session;
    ai_event_t last_event;
} app_ctx_t;

static inline void app_ctx_init(app_ctx_t *c, int16_t *check_buf) {
    memset(c, 0, sizeof(*c));
    c->state = APP_IDLE;
    c->check_buf = check_buf;
    c->last_pcm = nullptr;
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
        }
        if (c->check_fill >= APP_CHECK_BLOCKS) {
            ai_event_t e = AI_EV_NONE;
            ai_decision_reset();
            // 3 lan chay PHAI cach nhau > cooldown (WHEEZE 30s / SUSPECT 15s):
            // dung chung now_ms thi neu lan 1 ra WHEEZE, lan 2-3 bi cooldown
            // nuot -> e cuoi = NONE -> OLED khong bao gi hien ket qua CHECK.
            for (int i = 0; i < 3; i++) {
                c->session.now_ms = now_ms + (uint32_t)i *
                    ((uint32_t)AI_COOLDOWN_SEC * 1000UL + 1000UL);
                c->last_pcm = c->check_buf;
                e = ai_session_run(&c->session, c->check_buf, c->mel);
                // 06/11/2026: in ma quality gate + p_wheeze NGAY SAU tung lan chay, de
                // replay_board.py doc duoc q va p du ket qua cuoi la NONE (vote3 chua du).
                // Truoc day dong [AI] chi in khi co event -> mat thong tin khi NONE.
                Serial.printf("[Q] i=%d CODE=%d EV=%d PW=%.4f PN=%.4f PC=%.4f\n", i,
                              ai_last_quality, (int)e,
                              (double)c->session.last_prob[2],
                              (double)c->session.last_prob[0],
                              (double)c->session.last_prob[1]);
                APP_YIELD();
            }
            c->check_fill = 0;
            c->state = APP_IDLE;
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
            c->last_pcm = c->vad.cap;
            ai_event_t e = ai_session_run(&c->session, c->vad.cap, c->mel);
            if (e != AI_EV_NONE) c->last_event = e;
            return e;
        }
        return AI_EV_NONE;
    }
}
#endif
