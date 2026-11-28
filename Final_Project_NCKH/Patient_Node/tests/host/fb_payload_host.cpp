// Host harness cho logic thuan cua kenh Firebase + ghep noi BLE (khong Arduino).
// In moi ket qua 1 dong "KEY<TAB>VALUE"; tests/test_fb_payload.py bien dich, chay va kiem.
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
  fb_device_t d = {"OWNER456xyz", "Phòng ngủ \"bé\"", "80b54ee80bcc", "3.2", "v15", "MONITOR", -61};
  fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &d);
  line("dev_link", buf);
  fb_device_t hb = {NULL, NULL, "80b54ee80bcc", "3.2", "v15", "IDLE", 0};
  fb_build_device_commit(buf, sizeof(buf), "demo-proj", "DEV123abc", &hb);
  line("dev_heartbeat", buf);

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
  return 0;
}
