"""
=============================================================================
Module: test_ai_model.py
Mục đích: Kiểm thử mô hình AI nhận diện âm thanh hô hấp (Đã sửa lỗi Double Softmax)
=============================================================================
"""

import os
import sys
import glob
import numpy as np
import librosa
import librosa.display
import matplotlib.pyplot as plt
from scipy.signal import butter, sosfilt

# Cấu hình DSP cố định
SAMPLE_RATE    = 16000
DURATION       = 5.0
TOTAL_SAMPLES  = int(SAMPLE_RATE * DURATION)
LOW_CUT        = 100.0
HIGH_CUT       = 2000.0
FILTER_ORDER   = 5
PRE_COEF       = 0.97
N_MELS         = 64
N_FFT          = 1024
HOP_LENGTH     = 625
TOP_DB         = 80.0

# power_to_db(ref=np.max, top_db=TOP_DB) luôn kẹp mel_dB vào [-TOP_DB, 0] nên:
# GLOBAL_MIN/MAX là hằng số DẪN TỪ top_db (không phải hardcode thần bí). Nếu đổi top_db ở
# Colab thì đổi TOP_DB ở đây tương ứng (và xem lại ai_config.h).
GLOBAL_MIN     = -TOP_DB
GLOBAL_MAX     = 0.0
GLOBAL_RANGE   = GLOBAL_MAX - GLOBAL_MIN

CLASS_NAMES    = ['Normal (Bình thường)', 'Cough (Tiếng ho)', 'Wheeze (Tiếng thở rít Hen)']

# Quyết định chính thức: argmax mặc định; SUSPECTED chỉ sau debounce 2/3 cửa sổ.
# t_confirm=None nghĩa là KHÔNG có mức xác nhận (VAL không ngưỡng nào đạt P>=80%).
T_ALERT        = 0.10
T_CONFIRM      = None   # set số (vd 0.50) chỉ khi VAL đạt Precision>=80%
UNCERTAIN_THR  = 0.40
TEMPERATURE    = 1.0    # ghi đè từ Model_Output/temperature.json nếu có
DEBOUNCE_K     = 2
DEBOUNCE_N     = 3

def apply_temperature(probs, T=TEMPERATURE):
    if T is None or abs(T - 1.0) < 1e-6:
        return probs
    l = np.log(np.clip(probs, 1e-7, 1.0)) / T
    e = np.exp(l - l.max(axis=-1, keepdims=True))
    return e / e.sum(axis=-1, keepdims=True)

def decide_argmax(probs):
    """Quyết định đơn cửa sổ: argmax, UNCERTAIN nếu max<0.4."""
    p = probs
    if float(np.max(p)) < UNCERTAIN_THR:
        return -1, "UNCERTAIN"
    i = int(np.argmax(p))
    if i == 2:
        if T_CONFIRM is not None and float(p[2]) >= T_CONFIRM:
            return i, "WHEEZE"
        return i, "SUSPECTED_WHEEZE (chua co muc confirm)"
    return i, CLASS_NAMES[i]

class WheezeDebounce:
    """Debounce 2/3 cho luồng thời gian thực (PC hoặc ESP32 mirror).
    SUSPECTED_WHEEZE chỉ khi >=K/N cửa sổ liên tiếp p_wheeze>=T_ALERT."""
    def __init__(self, k=DEBOUNCE_K, n=DEBOUNCE_N, t_alert=T_ALERT):
        from collections import deque
        self.buf = deque(maxlen=n)
        self.k, self.n, self.t = k, n, t_alert
    def update(self, probs):
        self.buf.append(float(probs[2] >= self.t))
        if len(self.buf) == self.n and sum(self.buf) >= self.k:
            return 2, "SUSPECTED_WHEEZE (debounced 2/3)"
        return decide_argmax(probs)
    def reset(self):
        self.buf.clear()

def butter_bandpass(lowcut=LOW_CUT, highcut=HIGH_CUT, fs=SAMPLE_RATE, order=FILTER_ORDER):
    # SOS (second-order sections): ổn định số hơn b,a cho bậc 5, dễ port C++
    nyq = 0.5 * fs
    return butter(order, [lowcut / nyq, highcut / nyq], btype='band', output='sos')

def apply_bandpass_filter(data):
    return sosfilt(butter_bandpass(), data)

def pre_emphasis(signal, coef=PRE_COEF):
    return np.append(signal[0], signal[1:] - coef * signal[:-1])

def extract_mel_spectrogram(audio_path):
    y, _ = librosa.load(audio_path, sr=SAMPLE_RATE)
    y_fixed = librosa.util.fix_length(y, size=TOTAL_SAMPLES)
    y_norm = librosa.util.normalize(y_fixed)
    y_filtered = apply_bandpass_filter(y_norm)
    y_pre = pre_emphasis(y_filtered, PRE_COEF)
    mel_spec = librosa.feature.melspectrogram(
        y=y_pre, sr=SAMPLE_RATE, n_fft=N_FFT, hop_length=HOP_LENGTH,
        n_mels=N_MELS, fmin=LOW_CUT, fmax=HIGH_CUT, htk=False, norm='slaney'
    )
    mel_dB = librosa.power_to_db(mel_spec, ref=np.max, top_db=TOP_DB)
    return mel_dB, y_fixed, y_pre

def predict_tflite_int8(tflite_path, audio_path, save_plot_path=None):
    import warnings
    warnings.filterwarnings("ignore", message=".*tf.lite.Interpreter is deprecated.*")
    import tensorflow as tf
    try:
        from ai_edge_litert.interpreter import Interpreter as LiteRTInterpreter
        interpreter = LiteRTInterpreter(model_path=tflite_path)
    except Exception:
        interpreter = tf.lite.Interpreter(model_path=tflite_path)
    
    print(f"\n🎧 [TFLITE INT8] Đang phân tích file: {audio_path}")
    mel_dB, y_raw, y_pre = extract_mel_spectrogram(audio_path)
    
    # 1. Chuẩn hóa Global Min-Max (clip chống lệch ngoài [0,1] do làm tròn)
    mel_norm = np.clip((mel_dB - GLOBAL_MIN) / GLOBAL_RANGE, 0.0, 1.0)
    mel_input = np.expand_dims(np.expand_dims(mel_norm, axis=0), axis=-1).astype(np.float32)
    
    # 2. Load TFLite Model
    interpreter.allocate_tensors()
    
    in_details = interpreter.get_input_details()[0]
    out_details = interpreter.get_output_details()[0]
    
    in_scale, in_zero_point = in_details['quantization']
    out_scale, out_zero_point = out_details['quantization']
    
    # 3. Lượng tử hóa đầu vào INT8
    mel_int8 = np.clip(np.round(mel_input / in_scale + in_zero_point), -128, 127).astype(np.int8)
    
    # 4. Chạy suy luận
    interpreter.set_tensor(in_details['index'], mel_int8)
    interpreter.invoke()
    
    # 5. Đọc kết quả xác suất thực tế (KHÔNG bị Double Softmax)
    out_int8 = interpreter.get_tensor(out_details['index'])[0]
    out_probs = (out_int8.astype(np.float32) - out_zero_point) * out_scale
    out_probs = np.clip(out_probs, 0.0, 1.0)
    total = np.sum(out_probs)
    if total > 0:
        out_probs = out_probs / total
    # Hiệu chỉnh calibration (temperature fit trên VAL) + quyết định argmax chính thức
    out_probs = apply_temperature(out_probs.reshape(1, -1))[0]
    pred_idx, decision = decide_argmax(out_probs)
    pred_label = "UNCERTAIN (không chắc)" if pred_idx < 0 else CLASS_NAMES[pred_idx]
    if pred_idx < 0:
        pred_idx, confidence = int(np.argmax(out_probs)), float(np.max(out_probs)) * 100
    else:
        confidence = out_probs[pred_idx] * 100
    print(f"🧭 Quy tắc: argmax mặc định + UNCERTAIN<0.4 | debounce 2/3 cho stream ({decision})")
    
    print("=" * 60)
    print(f"🏆 KẾT LUẬN AI: {pred_label.upper()}")
    print(f"📊 Độ tin cậy thực tế : {confidence:.2f}%")
    print("-" * 60)
    print("📈 Phân bố xác suất chuẩn 3 lớp:")
    for i, name in enumerate(CLASS_NAMES):
        bar = "█" * int(out_probs[i] * 30)
        print(f"   • {name:28s}: {out_probs[i]*100:6.2f}% | {bar}")
    print("=" * 60)
    
    return pred_idx, confidence, out_probs

if __name__ == "__main__":
    print("Module test_ai_model.py đã cập nhật sửa lỗi Double Softmax!")
