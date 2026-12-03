#ifndef DUST_BASE_H
#define DUST_BASE_H
// Doi dien ap Vo cua GP2Y1014 -> PM2.5 uoc tinh, va quyet dinh so do co DUNG DUOC khong.
// Logic THUAN C, test tren may tinh: tests/host/dust_base_host.cpp.
//
// Vo phu thuoc ca bui LAN nguon cap. 02/12/2026 23:47: bat cong tac pin (diem do 1,4 V -> 4,5 V)
// lam Vo nhay ~0,36 V; muc "khong khi sach" cu khong con dung nen bao PM2.5 70-110 va canh bao
// "nguy co cao" suot dem. Nay nguon doi qua DB_RAIL_STEP_V thi bo so do, cho on dinh roi hoc lai.
// Danh doi: neu luc do khong khi dang ban that thi muc ban do bi coi la sach -> PM2.5 chi la so
// TUONG DOI. Nguon khong doi thi bui tang dot ngot (khoi, nhang) van duoc bao nhu cu.
#include <math.h>
#include <stdbool.h>
#include <string.h>

#define DB_V_PER_UG 0.005f        // datasheet: 0,5 V moi 0,1 mg/m3 (nguon 5 V)
#define DB_LED_MIN_DELTA_V 0.03f  // Vo sang - Vo tat
#define DB_SAT_V 3.4f             // Vo ~3,5-3,7 V la tran
#define DB_PM_MAX 500.0f          // dai tuyen tinh ~0,5 mg/m3
#define DB_OK_STREAK 6            // 6 lan do tot lien tiep (1 phut) moi tin
#define DB_SETTLE 6               // bo 6 lan do (1 phut) sau khi nguon doi
#define DB_RAIL_STEP_V 0.3f       // nguon doi qua muc nay -> hoc lai
#define DB_RAIL_MIN_V 2.8f        // duoi muc nay: khong co pin, so vo nghia (day ho)
#define DB_DRIFT_V_PER_H 0.02f    // muc sach troi len rat cham (nhiet do)

typedef struct {
  float base;      // muc "khong khi sach" dang dung, < 0 = chua co
  float cal_base;  // muc do nguoi dung hieu chinh (pmcal), < 0 = khong co
  float cal_rail;  // nguon luc hieu chinh, < 0 = khong ro
  float rail_ref;  // nguon luc hoc muc sach, < 0 = chua co
  int settle;      // so lan do con phai bo
  int ok_n;
  float hist[3];
  int hn;
  bool led_ok, sat;
} dust_base_t;

static inline void db_init(dust_base_t *d, float cal_base, float cal_rail) {
  memset(d, 0, sizeof(*d));
  d->base = -1.0f;
  d->rail_ref = -1.0f;
  d->cal_base = cal_base;
  d->cal_rail = cal_rail;
}

static inline float db_rail_class(float v) { return v < DB_RAIL_MIN_V ? 0.0f : v; }

static inline void db_drop_history(dust_base_t *d) {
  d->ok_n = 0;
  d->hn = 0;
}

static inline float db_median(const dust_base_t *d) {
  if (d->hn <= 0) return 0.0f;
  if (d->hn == 1) return d->hist[0];
  if (d->hn == 2) return 0.5f * (d->hist[0] + d->hist[1]);
  float x = d->hist[0], y = d->hist[1], z = d->hist[2];
  if (x > y) { float t = x; x = y; y = t; }
  if (y > z) y = z;
  return x > y ? x : y;
}

// on/off: Vo luc LED sang / tat (V). rail: dien ap diem do pin (V). warm: da qua 1 phut khoi dong.
// dt_h: thoi gian tu lan do truoc (gio). *pm = PM2.5 (trung vi 3 lan). Tra ve DUNG DUOC hay khong.
static inline bool db_step(dust_base_t *d, float on, float off, float rail, bool warm, float dt_h,
                           float *pm) {
  const float rc = db_rail_class(rail);
  d->led_ok = (on - off) > DB_LED_MIN_DELTA_V;
  d->sat = on >= DB_SAT_V;
  *pm = db_median(d);
  if (!warm) {
    db_drop_history(d);
    return false;
  }
  if (d->rail_ref < 0.0f) {
    d->rail_ref = rc;
  } else if (fabsf(rc - d->rail_ref) > DB_RAIL_STEP_V) {
    d->rail_ref = rc;
    d->base = -1.0f;
    d->settle = DB_SETTLE;
    db_drop_history(d);
  }
  if (d->settle > 0) {
    d->settle--;
    return false;
  }
  if (!d->led_ok || d->sat) {
    db_drop_history(d);
    return false;
  }
  if (d->base < 0.0f) {
    // Hieu chinh chi dung khi nguon con giong luc hieu chinh; khong thi coi hien tai la sach.
    bool cal_ok = d->cal_base > 0.0f &&
                  (d->cal_rail < 0.0f || fabsf(rc - d->cal_rail) <= DB_RAIL_STEP_V);
    d->base = cal_ok ? d->cal_base : on;
  } else {
    d->base += DB_DRIFT_V_PER_H * dt_h;
  }
  if (on < d->base) d->base = on;

  float v = (on - d->base) / DB_V_PER_UG;
  if (v < 0.0f) v = 0.0f;
  if (v > DB_PM_MAX) {
    db_drop_history(d);
    return false;
  }
  if (d->hn < 3) {
    d->hist[d->hn++] = v;
  } else {
    d->hist[0] = d->hist[1];
    d->hist[1] = d->hist[2];
    d->hist[2] = v;
  }
  if (d->ok_n < DB_OK_STREAK) d->ok_n++;
  *pm = db_median(d);
  return d->ok_n >= DB_OK_STREAK;
}
#endif
