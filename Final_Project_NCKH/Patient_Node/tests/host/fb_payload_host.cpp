// Host harness cho logic thuan cua kenh Firebase + ghep noi BLE (khong Arduino).
// In moi ket qua 1 dong "KEY<TAB>VALUE"; tests/test_fb_payload.py bien dich, chay va kiem.
#include <math.h>
#include <stdio.h>

#include "cloud/fb_payload.h"
#include "network/ble_prov_proto.h"

static char buf[4096];

static void line(const char *k, const char *v) { printf("%s\t%s\n", k, v); }

int main() {
  // 1) Bang quyet dinh upload
  for (int ev = 0; ev <= 7; ev++)
    for (int chk = 0; chk <= 1; chk++) {
      char k[32];
      snprintf(k, sizeof(k), "upload_%d_%d", ev, chk);
      line(k, fb_should_upload(ev, chk != 0) ? "1" : "0");
    }

  // 2) WHEEZE trong MONITOR, co HR + SpO2
  fb_event_t e;
  fb_event_from_ai(&e, FB_EV_WHEEZE, false, 0.20f, 0.05f, 0.75f, 75, 82, 96.5f, 123, 0);
  line("ev_wheeze_docid", e.doc_id);
  fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.2", &e);
  line("ev_wheeze", buf);

  // 3) CHECK BAD_AUDIO (CLIPPING), khong vitals, xac suat ngoai [0,1] phai bi kep
  fb_event_from_ai(&e, FB_EV_BAD_AUDIO, true, 1.5f, -0.2f, 0.0f, 0, 0, -1.0f, 7, 2);
  fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.2", &e);
  line("ev_bad", buf);

  // 4) Tom tat phien MONITOR
  fb_event_summary(&e, 9, 0xABCDEF01u, 3600, 50, 4, 2, 1, 3);
  line("sum_docid", e.doc_id);
  fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.2", &e);
  line("ev_summary", buf);

  // 5) Device upsert voi ten co dau ngoac kep + tieng Viet
  fb_device_t d = {"OWNER456xyz", "Phòng ngủ \"bé\"", "80b54ee80bcc", "3.2", "v15", "MONITOR", -61, NULL, NULL};
  fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &d);
  line("dev_link", buf);
  fb_device_t hb = {NULL, NULL, "80b54ee80bcc", "3.2", "v15", "IDLE", 0, NULL, NULL};
  fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hb);
  line("dev_heartbeat", buf);

  // 5b) Moi truong BME280: heartbeat kem env + su kien kem env + mien do
  fb_env_t env;
  fb_env_set(&env, 27.349f, 64.96f, 1008.04f);
  fb_device_t hbe = {NULL, NULL, "80b54ee80bcc", "3.3", "v15", "IDLE", -40, &env, NULL};
  fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hbe);
  line("dev_heartbeat_env", buf);
  fb_env_t bad_env;
  fb_env_set(&bad_env, -142.0f, 50.0f, 1000.0f);  // day I2C long -> so vo ly
  fb_device_t hbx = {NULL, NULL, "80b54ee80bcc", "3.3", "v15", "IDLE", 0, &bad_env, NULL};
  fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hbx);
  line("dev_heartbeat_badenv", buf);
  fb_event_from_ai(&e, FB_EV_WHEEZE, true, 0.10f, 0.05f, 0.85f, 85, 0, -1.0f, 245, 0);
  e.env = env;
  fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.3", &e);
  line("ev_wheeze_env", buf);
  {
    fb_env_t x;
    char r[96];
    // Goi tuan tu: thu tu tinh doi so cua snprintf khong xac dinh, (int)x.valid phai doc
    // SAU lan goi cuoi (truoc day doc nham bo nho chua khoi tao).
    int rr[7] = {fb_env_set(&x, -40.0f, 0.0f, 300.0f), fb_env_set(&x, 85.0f, 100.0f, 1100.0f),
                 fb_env_set(&x, 85.1f, 50.0f, 1000.0f), fb_env_set(&x, 25.0f, 100.5f, 1000.0f),
                 fb_env_set(&x, 25.0f, 50.0f, 299.0f), fb_env_set(&x, NAN, 50.0f, 1000.0f),
                 fb_env_set(&x, 25.0f, NAN, 1000.0f)};
    snprintf(r, sizeof(r), "%d,%d,%d,%d,%d,%d,%d,%d", rr[0], rr[1], rr[2], rr[3], rr[4], rr[5],
             rr[6], (int)x.valid);
    line("env_ranges", r);
    fb_env_set(&x, -5.26f, 30.04f, 1013.25f);
    snprintf(r, sizeof(r), "%.1f,%.1f,%.1f", (double)x.t_c, (double)x.rh, (double)x.p_hpa);
    line("env_round", r);
  }

  // 6) Bo dem nho / thieu owner -> 0, khong JSON cut
  char small[64];
  fb_event_from_ai(&e, FB_EV_WHEEZE, false, 0.2f, 0.05f, 0.75f, 75, 0, -1.0f, 1, 0);
  size_t n1 = fb_build_event_commit(small, sizeof(small), "p", "d", "o", "3.2", &e);
  size_t n2 = fb_build_event_commit(buf, sizeof(buf), "p", "d", "", "3.2", &e);
  snprintf(small, sizeof(small), "%zu,%zu", n1, n2);
  line("overflow_and_missing", small);

  // 7) Doc JSON tra ve
  const char *resp =
      "{\n  \"kind\": \"identitytoolkit#SignupNewUserResponse\",\n  \"idToken\": \"eyJ.a\\\"b\\\\c\",\n"
      "  \"refreshToken\" : \"AMf-vB_x\",\n  \"expiresIn\": \"3600\",\n  \"localId\": \"Zk9QxYz12\",\n"
      "  \"name\": \"Ph\\u00f2ng\"\n}";
  char v[128];
  fb_json_get_str(resp, "idToken", v, sizeof(v));
  line("json_idToken", v);
  fb_json_get_str(resp, "refreshToken", v, sizeof(v));
  line("json_refreshToken", v);
  fb_json_get_str(resp, "localId", v, sizeof(v));
  line("json_localId", v);
  fb_json_get_str(resp, "name", v, sizeof(v));
  line("json_name", v);
  line("json_missing", fb_json_get_str(resp, "nope", v, sizeof(v)) ? "1" : "0");
  char tiny[4];
  line("json_too_small", fb_json_get_str(resp, "localId", tiny, sizeof(tiny)) ? "1" : "0");

  // 8) urlencode
  fb_urlencode("AMf-vB_x+/=.~", v, sizeof(v));
  line("urlenc", v);

  // 9) CONFIG tu app
  ble_prov_config_t c;
  const char *r = ble_prov_parse_config(
      "{\"ssid\":\"Nha Tro 2.4G\",\"pass\":\"p@ss \\\"word\\\"\",\"owner\":\"uidOWNER123\","
      "\"name\":\"Ph\\u00f2ng ng\\u1ee7\",\"blynk\":\"\"}",
      &c);
  printf("cfg_ok\t%s|%s|%s|%s|%s|%s\n", r, c.ssid, c.pass, c.owner, c.name, c.blynk);
  r = ble_prov_parse_config("{\"owner\":\"uidOWNER123\"}", &c);
  printf("cfg_owner_only\t%s|%s|%s\n", r, c.ssid, c.name);
  line("cfg_no_owner", ble_prov_parse_config("{\"ssid\":\"x\",\"pass\":\"y\"}", &c));
  line("cfg_not_json", ble_prov_parse_config("ssid=x", &c));
  line("cfg_long_ssid",
       ble_prov_parse_config("{\"owner\":\"uidOWNER123\",\"ssid\":\"0123456789012345678901234567890123\"}", &c));

  // 10) STATUS / INFO
  ble_prov_status_json(buf, sizeof(buf), "wifi_fail", "", "", "wrong_password");
  line("status", buf);
  ble_prov_info_json(buf, sizeof(buf), "80b54ee80bcc", "3.2", "v15", true, false, "DEV123abc");
  line("info", buf);

  // 11) Ma ly do WiFi
  printf("wifi_err\t%s,%s,%s,%s,%s\n", ble_prov_wifi_err(202), ble_prov_wifi_err(15),
         ble_prov_wifi_err(201), ble_prov_wifi_err(8), ble_prov_wifi_err(0));
  // 9) Bui PM2.5 + pin: heartbeat kem env.pm25 + battery; chi co bui (BME280 hong)
  {
    fb_env_t ep;
    fb_env_set(&ep, 27.349f, 64.96f, 1008.04f);
    fb_env_set_pm(&ep, true, 42.36f);
    fb_batt_t bt;
    fb_batt_set(&bt, 3.876f, 63);
    fb_device_t hpb = {NULL, NULL, "80b54ee80bcc", "3.4", "v15", "IDLE", -50, &ep, &bt};
    fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hpb);
    line("dev_heartbeat_pm_batt", buf);

    fb_env_t only_pm;
    fb_env_set(&only_pm, NAN, 50.0f, 1000.0f);
    fb_env_set_pm(&only_pm, true, 12.0f);
    fb_device_t hpm = {NULL, NULL, "80b54ee80bcc", "3.4", "v15", "IDLE", 0, &only_pm, NULL};
    fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hpm);
    line("dev_heartbeat_pm_only", buf);

    fb_batt_t no_bt;
    memset(&no_bt, 0, sizeof(no_bt));
    fb_device_t hnb = {NULL, NULL, "80b54ee80bcc", "3.4", "v15", "IDLE", 0, NULL, &no_bt};
    fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hnb);
    line("dev_heartbeat_no_batt", buf);

    // 10) Su kien moi truong: canh bao (co dp3h, pin, env+pm) va bao cao dinh ky (toi thieu)
    fb_event_t ea;
    fb_event_env(&ea, "ENV_ALERT", "high", 77, 0xabcu, "PM25_HIGH,HUMID_HIGH", true, -3.46f);
    ea.env = ep;
    ea.batt = bt;
    line("ev_env_alert_docid", ea.doc_id);
    fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.4", &ea);
    line("ev_env_alert", buf);

    fb_event_t er;
    fb_event_env(&er, "ENV_REPORT", "info", 78, 0x1u, "", false, 0.0f);
    fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.4", &er);
    line("ev_env_report", buf);

    fb_event_t eb;
    fb_event_env(&eb, "BATTERY_LOW", "watch", 79, 0x2u, "", true, 500.0f);  // dp3h vo ly -> bo
    fb_build_event_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", "OWNER456xyz", "3.4", &eb);
    line("ev_battery_low", buf);

    fb_batt_t x;
    fb_env_t y;
    char r[64];
    snprintf(r, sizeof(r), "%d,%d,%d,%d,%d|%d,%d,%d", fb_batt_set(&x, 2.5f, 0),
             fb_batt_set(&x, 4.5f, 100), fb_batt_set(&x, 4.6f, 50), fb_batt_set(&x, 3.7f, 101),
             fb_batt_set(&x, NAN, 50), fb_env_set_pm(&y, true, 1000.0f),
             fb_env_set_pm(&y, true, -1.0f), fb_env_set_pm(&y, false, 10.0f));
    line("batt_pm_ranges", r);
  }

  return 0;
}
