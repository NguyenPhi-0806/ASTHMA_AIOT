// Host harness cho env_alert.h (logic thuan, khong Arduino). Mo phong tung kich ban theo
// phut (moi phut = 1 lan env_monitor_step), in "KEY<TAB>VALUE"; tests/test_env_alert.py kiem.
#include <math.h>
#include <stdio.h>
#include <string>

#include "env_alert.h"

static void line(const char *k, const std::string &v) { printf("%s\t%s\n", k, v.c_str()); }

typedef env_sample_t (*sample_fn)(int minute);

// Chay `minutes` phut. Tra ve "phut:HANH_DONG:muc:ly_do;..." (chi cac phut co hanh dong).
static std::string run(sample_fn f, int minutes, long report_min = ENV_REPORT_DEFAULT_MIN,
                       int force_report_at = -1) {
  env_monitor_t m;
  env_monitor_init(&m, report_min);
  std::string out;
  for (int t = 0; t < minutes; t++) {
    if (t == force_report_at) env_monitor_request_report(&m);
    env_sample_t s = f(t);
    env_eval_t ev;
    env_action_t a = env_monitor_step(&m, &s, 100000u + (uint32_t)t * ENV_STEP_MS, &ev);
    if (a == ENV_ACT_NONE) continue;
    char rs[96];
    env_reasons_str(ev.reasons, rs, sizeof(rs));
    char buf[160];
    snprintf(buf, sizeof(buf), "%s%d:%s:%s:%s", out.empty() ? "" : ";", t,
             a == ENV_ACT_ALERT ? "ALERT" : "REPORT",
             a == ENV_ACT_ALERT ? env_level_severity(ev.level) : "info", rs);
    out += buf;
  }
  return out;
}

static env_sample_t base(void) {
  env_sample_t s;
  s.bme_ok = true;
  s.t_c = 27.0f;
  s.rh = 60.0f;
  s.p_hpa = 1008.0f;
  s.pm_ok = true;
  s.pm25 = 12.0f;
  return s;
}

static env_sample_t calm(int) { return base(); }

// Bui: 40 (chu y) tu phut 10..39, 60 (cao) 40..59, 10 tu 60..79, lai 40 tu 80.
static env_sample_t pm_episode(int t) {
  env_sample_t s = base();
  if (t >= 10 && t < 40) s.pm25 = 40.0f;
  else if (t >= 40 && t < 60) s.pm25 = 60.0f;
  else if (t >= 60 && t < 80) s.pm25 = 10.0f;
  else if (t >= 80) s.pm25 = 40.0f;
  return s;
}

// Dao dong quanh nguong 35,5: vao 37 (phut 5..9), roi 32..34 -> van trong dot (tre 5).
static env_sample_t pm_hyst(int t) {
  env_sample_t s = base();
  if (t >= 5 && t < 10) s.pm25 = 37.0f;
  else if (t >= 10) s.pm25 = (t % 2) ? 32.0f : 34.0f;
  return s;
}

// Gai nhieu 2 phut -> khong bao.
static env_sample_t pm_spike(int t) {
  env_sample_t s = base();
  if (t == 20 || t == 21) s.pm25 = 300.0f;
  return s;
}

// Ap suat giam deu 1,5 hPa/gio (thoi tiet xau di) bat dau tu phut 0.
static env_sample_t pressure_fall(int t) {
  env_sample_t s = base();
  s.p_hpa = 1010.0f - 1.5f * (float)t / 60.0f;
  return s;
}

// Nhiet do tang 25 -> 31 C trong 40 phut (chua qua 32 nhung doi dot ngot).
static env_sample_t temp_swing(int t) {
  env_sample_t s = base();
  float x = t < 30 ? 25.0f : (t < 70 ? 25.0f + 6.0f * (float)(t - 30) / 40.0f : 31.0f);
  s.t_c = x;
  return s;
}

static env_sample_t dry_air(int) {
  env_sample_t s = base();
  s.rh = 25.0f;
  return s;
}

// Nom am 90 % keo dai 4 gio: canh bao cao 1 lan, nhac lai sau 3 gio.
static env_sample_t humid_long(int) {
  env_sample_t s = base();
  s.rh = 90.0f;
  return s;
}

static env_sample_t no_sensor(int) {
  env_sample_t s;
  s.bme_ok = false;
  s.pm_ok = false;
  s.t_c = s.rh = s.p_hpa = s.pm25 = 0.0f;
  return s;
}

// Chi co bui (BME280 hong): van bao cao + canh bao bui.
static env_sample_t pm_only(int t) {
  env_sample_t s = no_sensor(t);
  s.pm_ok = true;
  s.pm25 = t >= 30 ? 70.0f : 8.0f;
  return s;
}

int main() {
  line("calm_3h", run(calm, 300));
  line("calm_report30", run(calm, 95, 30));
  line("calm_force", run(calm, 20, 120, 7));
  line("pm_episode", run(pm_episode, 100));
  line("pm_hyst", run(pm_hyst, 60));
  line("pm_spike", run(pm_spike, 60));
  line("pressure_fall", run(pressure_fall, 200));
  line("temp_swing", run(temp_swing, 100));
  line("dry_air", run(dry_air, 30));
  line("humid_long", run(humid_long, 250));
  line("no_sensor", run(no_sensor, 300, 5));
  line("pm_only", run(pm_only, 40, 20));

  // Pin yeu: 40,20,16,15,15,14(gui),13,10,...; len 26 (dat lai) roi xuong 12 -> gui lai.
  {
    env_batlow_t b = {};
    const int seq[] = {40, 20, 16, 15, 15, 14, 13, 10, 9, 26, 12, 12, 12, 11};
    std::string o;
    for (unsigned i = 0; i < sizeof(seq) / sizeof(seq[0]); i++)
      if (env_batlow_step(&b, true, seq[i])) o += (o.empty() ? "" : ",") + std::to_string(i);
    line("batlow", o);
    env_batlow_t c = {};
    std::string o2;
    for (int i = 0; i < 6; i++)  // khong chay pin (USB) -> khong bao
      if (env_batlow_step(&c, false, 5)) o2 += std::to_string(i);
    line("batlow_usb", o2);
  }

  char rs[96];
  env_reasons_str(ENV_R_PM25 | ENV_R_PRESS_DROP | ENV_R_HUMID_LOW, rs, sizeof(rs));
  line("reasons_str", rs);
  char small[8];
  size_t n = env_reasons_str(ENV_R_PM25 | ENV_R_PRESS_DROP, small, sizeof(small));
  line("reasons_small", std::to_string(n) + "|" + small);
  line("clamp", std::to_string(env_clamp_report_min(0)) + "," +
                    std::to_string(env_clamp_report_min(60)) + "," +
                    std::to_string(env_clamp_report_min(99999)));
  return 0;
}
