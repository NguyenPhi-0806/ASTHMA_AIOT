#ifndef SUPABASE_UPLOADER_H
#define SUPABASE_UPLOADER_H

#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

// Khoi tao task nen upload HTTPS len Supabase (cap buffer WAV 160KB trong PSRAM).
// Tu dong vo hieu hoa neu SUPABASE_URL / SUPABASE_ANON_KEY rong trong secrets.h.
bool supabase_init(void);

// Day su kien (+ clip PCM16 5s tuy chon) vao hang doi upload khong chan loop chinh.
// spo2_pct: SpO2 % (70..100), truyen <0 neu khong co cam bien / chua co tay.
// pcm: con tro mang int16_t 16kHz mono (co the NULL neu chi gui JSON).
// n_samples: so mau (mac dinh 80000 = 5s).
bool supabase_enqueue(const char *node_id, uint32_t seq, uint8_t event_code,
                      const char *event_label, uint8_t conf,
                      float p_normal, float p_cough, float p_wheeze,
                      int hr, float spo2_pct, bool from_check,
                      const int16_t *pcm, size_t n_samples);

bool supabase_isEnabled(void);

#endif // SUPABASE_UPLOADER_H
