"""
=============================================================================
Module: dsp_utils.py
Mục đích: Tiền xử lý tín hiệu âm thanh hô hấp và trích xuất Mel-Spectrogram
Đồng bộ 100% với firmware DSP C++ trên ESP32-S3
=============================================================================
"""

import numpy as np
import librosa
from scipy.signal import butter, sosfilt

# Tham số mặc định cố định theo đề cương nghiên cứu và ESP32-S3 firmware
SAMPLE_RATE    = 16000          # 16 kHz
DURATION       = 5.0            # 5.0 giây
TOTAL_SAMPLES  = int(SAMPLE_RATE * DURATION)  # 80,000 mẫu

LOW_CUT        = 100.0          # 100 Hz
HIGH_CUT       = 2000.0         # 2000 Hz
FILTER_ORDER   = 5              # Butterworth Order 5
PRE_COEF       = 0.97           # Pre-emphasis coefficient

N_MELS         = 64             # 64 Mel bands
N_FFT          = 1024           # 1024 FFT points
HOP_LENGTH     = 625            # Hop length -> 80,000 / 625 = 128 (+1) = 129 frames
TOP_DB         = 80.0           # Dynamic range 80 dB

def butter_bandpass(lowcut=LOW_CUT, highcut=HIGH_CUT, fs=SAMPLE_RATE, order=FILTER_ORDER):
    """Thiết kế bộ lọc số Butterworth Bandpass dạng SOS (Second-Order Sections).
    SOS ổn định số hơn dạng b,a (quan trọng với bậc 5) và dễ port sang C++ (chuỗi biquad)."""
    nyq = 0.5 * fs
    low = lowcut / nyq
    high = highcut / nyq
    sos = butter(order, [low, high], btype='band', output='sos')
    return sos

def apply_bandpass_filter(data, lowcut=LOW_CUT, highcut=HIGH_CUT, fs=SAMPLE_RATE, order=FILTER_ORDER):
    """Áp dụng bộ lọc thông dải lọc tạp âm ngoài dải hô hấp"""
    return sosfilt(butter_bandpass(lowcut, highcut, fs, order=order), data)

def pre_emphasis(signal, coef=PRE_COEF):
    """Bộ lọc Pre-emphasis tăng cường năng lượng dải tần số cao của tiếng rít hen"""
    return np.append(signal[0], signal[1:] - coef * signal[:-1])

def process_audio_file(file_path, sr=SAMPLE_RATE, duration=DURATION):
    """
    Quy trình 6 bước tiền xử lý chuẩn mực:
    1. Load audio & fix length về 80,000 mẫu (5.0s ở 16kHz)
    2. Chuẩn hóa biên độ [-1.0, 1.0]
    3. Bộ lọc Butterworth Bandpass [100Hz - 2000Hz] bậc 5
    4. Bộ lọc Pre-emphasis (hệ số 0.97)
    5. STFT & Mel-Spectrogram (64 Mels, hop 625, n_fft 1024, norm='slaney')
    6. Chuyển sang dB scale (ref=np.max, top_db=80.0) -> Output shape: (64, 129)
    """
    y, _ = librosa.load(file_path, sr=sr)
    y_fixed = librosa.util.fix_length(y, size=int(sr * duration))
    y_norm = librosa.util.normalize(y_fixed)
    y_filtered = apply_bandpass_filter(y_norm, LOW_CUT, HIGH_CUT, sr, FILTER_ORDER)
    y_pre = pre_emphasis(y_filtered, PRE_COEF)
    mel_spec = librosa.feature.melspectrogram(
        y=y_pre,
        sr=sr,
        n_fft=N_FFT,
        hop_length=HOP_LENGTH,
        n_mels=N_MELS,
        fmin=LOW_CUT,
        fmax=HIGH_CUT,
        htk=False,
        norm='slaney'
    )
    mel_dB = librosa.power_to_db(mel_spec, ref=np.max, top_db=TOP_DB)
    return mel_dB
