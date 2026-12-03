// Host test cho sensors/dust_base.h. Chay tu thu muc Patient_Node:
//   g++ -std=c++17 -Wall -Wextra -I main tests/host/dust_base_host.cpp -o /tmp/db && /tmp/db
#include <stdio.h>

#include "sensors/dust_base.h"

static int g_fail = 0;
#define EXPECT(cond, msg)                            \
  do {                                               \
    if (!(cond)) {                                   \
      printf("FAIL: %s (line %d)\n", msg, __LINE__); \
      g_fail++;                                      \
    }                                                \
  } while (0)

static const float DT = 10.0f / 3600.0f;

typedef struct {
  bool usable;
  float pm, max_pm;
  int n_usable;
} res_t;

// n lan do (10 s/lan) voi cung 1 muc tin hieu.
static res_t run(dust_base_t *d, int n, float on, float rail, float off = 0.0f, bool warm = true) {
  res_t r = {false, 0, 0, 0};
  for (int i = 0; i < n; i++) {
    r.usable = db_step(d, on, off, rail, warm, DT, &r.pm);
    if (r.usable) {
      r.n_usable++;
      if (r.pm > r.max_pm) r.max_pm = r.pm;
    }
  }
  return r;
}

int main() {
  dust_base_t d;

  // Khoi dong: 1 phut dau khong dung, sau do can 6 lan tot.
  db_init(&d, -1, -1);
  EXPECT(run(&d, 6, 0.56f, 1.41f, 0, false).n_usable == 0, "chua warm: khong dung");
  EXPECT(!run(&d, 5, 0.56f, 1.41f).usable, "5 lan tot: chua du");
  res_t r = run(&d, 1, 0.56f, 1.41f);
  EXPECT(r.usable && r.pm < 1.0f, "lan thu 6: dung duoc, PM ~0");

  // Dem 02/12: dang PM ~2 (1,41 V), bat cong tac -> 4,47 V va Vo nhay 0,36 V roi giu ca dem.
  r = run(&d, 30, 0.57f, 1.41f);
  EXPECT(r.usable && r.pm < 5.0f, "truoc khi bat cong tac PM thap");
  r = run(&d, 12 * 360, 0.93f, 4.47f);  // 12 gio
  EXPECT(r.max_pm < 35.5f, "ca dem khong vuot nguong bao 35,5 (truoc day 70-110)");
  EXPECT(r.usable, "sau khi hoc lai thi dung duoc");

  // Ngay sau khi nguon doi phai im it nhat 1 phut on dinh + 1 phut xac nhan.
  db_init(&d, -1, -1);
  run(&d, 20, 0.56f, 1.41f);
  EXPECT(run(&d, DB_SETTLE + DB_OK_STREAK - 1, 0.93f, 4.47f).n_usable == 0, "2 phut dau: khong dung");

  // Nguon KHONG doi ma bui tang that (khoi): van bao day du.
  r = run(&d, 30, 0.93f, 4.47f);
  EXPECT(r.usable && r.pm < 1.0f, "truoc khoi");
  r = run(&d, 12, 0.93f + 0.30f, 4.45f);  // +60 ug/m3
  EXPECT(r.usable && r.pm > 55.5f, "khoi that van vuot nguong nguy co cao");

  // Pin xa cham 4,20 -> 3,90 V: moi buoc nho, khong hoc lai lien tuc.
  db_init(&d, -1, -1);
  run(&d, 20, 0.80f, 4.20f);
  int usable = 0, total = 0;
  for (int i = 0; i < 600; i++) {
    float pm;
    usable += db_step(&d, 0.80f, 0, 4.20f - 0.29f * i / 600.0f, true, DT, &pm);
    total++;
  }
  EXPECT(usable == total, "pin xa cham duoi 0,3 V: khong gian doan");

  // Day ho: 0,1 V <-> 1,4 V deu la "khong co pin", khong hoc lai.
  db_init(&d, -1, -1);
  run(&d, 20, 0.56f, 0.12f);
  EXPECT(run(&d, 1, 0.56f, 1.45f).usable, "nhieu duoi 2,8 V khong lam mat so do");

  // Day long: cham tran 3,78 V (643 ug/m3) / LED khong chop -> khong dung, phai tot lai 1 phut.
  EXPECT(!run(&d, 5, 3.78f, 1.41f).usable, "cham tran: khong dung");
  EXPECT(!run(&d, 5, 0.56f, 1.41f).usable, "tot lai 5 lan: chua du");
  EXPECT(run(&d, 1, 0.56f, 1.41f).usable, "tot lai 6 lan: dung duoc");
  EXPECT(!run(&d, 1, 0.02f, 1.41f).usable, "LED khong chop: khong dung");
  run(&d, 10, 0.56f, 1.41f);
  EXPECT(!run(&d, 1, 0.56f + 2.60f, 1.41f).usable, "> 500 ug/m3: khong dung");

  // Hieu chinh: dung khi nguon giong luc hieu chinh, bo qua khi nguon khac.
  db_init(&d, 0.60f, 4.10f);
  r = run(&d, 10, 0.80f, 4.00f);
  EXPECT(r.usable && r.pm > 35.0f && r.pm < 45.0f, "hieu chinh con hieu luc: ~40");
  db_init(&d, 0.60f, 4.10f);
  r = run(&d, 10, 0.80f, 1.41f);
  EXPECT(r.usable && r.pm < 1.0f, "nguon khac luc hieu chinh: hoc lai");

  if (g_fail == 0) printf("PASS dust_base\n");
  return g_fail ? 1 : 0;
}
