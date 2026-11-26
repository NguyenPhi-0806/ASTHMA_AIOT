# A/B DSP `C4` (`pre=0, 40 Mel, FFT 2048`) vs `F0` (`pre=0.97, 64 Mel, FFT 1024`)

Chạy ngày 20/11/2026 trên Colab T4 (`c4ab`), script `tools/build_c4_features.py` + `tools/train_c4_ab.py`,
trên **đúng 5-fold ICBHI sạch + phân tầng (118 bệnh nhân, cùng công thức `v13_kd`: MobileNetV2 KD → Student 175 KB)**.

## Kết quả đối chứng 5-fold (ICBHI sạch)

| Chỉ số | `F0` hiện tại (`pre=0.97`, `64 Mel`, `FFT 1024`) | `C4` (`pre=0`, `40 Mel`, `FFT 2048`) | Δ (`C4 − F0`) |
|---|---:|---:|---:|
| **Student 175 KB — Wheeze AUC** | **0.7723 ± 0.0803** | 0.7222 ± 0.0945 | **−0.0501** |
| *Teacher MobileNetV2 — Wheeze AUC* | 0.7669 ± 0.0791 | 0.7748 ± 0.0606 | +0.0079 |
| Normal recall | **0.8632 ± 0.1277** | 0.8339 ± 0.1560 | −0.0293 |
| Recall @.3132 | **0.6290 ± 0.1074** | 0.5466 ± 0.1431 | −0.0824 |
| Precision @.3132 | **0.5681 ± 0.0929** | 0.5547 ± 0.1563 | −0.0134 |
| Precision @.1665 | **0.3936 ± 0.0803** | 0.3541 ± 0.0828 | −0.0395 |
| Board cough recall | **0.9086 ± 0.0239** | 0.8800 ± 0.0128 | −0.0286 |

## Giải thích & Kết luận

- **Kết luận:** **Bác bỏ chuyển sang `C4`, giữ nguyên DSP `F0` (`pre=0.97, 64 Mel, FFT 1024`) và bản `v14_hflung` (`0.7856 ± 0.0924`) đang deploy trên ESP32-S3.**
- **Nguyên nhân:** Với Teacher MobileNetV2 (có phóng ảnh lên `96×128`), `C4` hơi nhỉnh hơn (`+0.0079`). Tuy nhiên với Student TinyML 4 tầng `MaxPooling2D(2)`, `40 Mel` bị nén chiều tần số xuống chỉ còn `2` hàng (`40/16=2`) so với `4` hàng của `64 Mel` (`64/16=4`), đồng thời bỏ `pre-emphasis` làm mất lực nhấn dải harmonic khò khè 400–1600 Hz so với tiếng thở/tim trầm 100–300 Hz → tụt hẳn **−5.0 điểm AUC** và **−8.2 điểm Recall @.3132**.
