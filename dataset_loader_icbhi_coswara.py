"""
=============================================================================
Module: dataset_loader_icbhi_coswara.py
Mục đích: Tải, phân tích annotation và trích xuất dữ liệu từ 2 bộ dataset chuẩn:
  1. ICBHI 2017 Respiratory Sound Database (Wheeze / Normal)
  2. Coswara Dataset (Cough / Breathing)
Chuẩn hóa độ dài 5.0s (80,000 mẫu ở 16kHz)
=============================================================================
"""

import os
import glob
import librosa
import soundfile as sf
import numpy as np
import random
from scipy.signal import butter, sosfilt

TARGET_SR = 16000
SEGMENT_DURATION = 5.0  # 5.0 giây (80,000 mẫu ở 16kHz)
TARGET_SAMPLES = int(TARGET_SR * SEGMENT_DURATION)
MIN_SEGMENT_SEC = 0.5    # đoạn annotation ngắn hơn sẽ bị bỏ (zero-pad đa số -> nhiễu nhãn)

# LƯU Ý CHỈNH CHU (đồng bộ notebook Bước 3 mới):
# Hàm parse_and_slice_icbhi() dưới đây là bản CŨ (cắt từng đoạn annotation rồi
# fix_length -> segment nhiều zero-pad, mel gần trống, là nguyên nhân bỏ sót Wheeze).
# Bản CHUẨN đang dùng trên Colab: gom interval cùng nhãn + cửa sổ trượt 5s stride 2.5s,
# yêu cầu >=2.5s âm thanh thật. Giữ hàm cũ chỉ để tương thích ngược, train chính quy
# phải dùng bản sliding-window trong make_colab_notebook.py / .ipynb.

def parse_and_slice_icbhi(icbhi_raw_dir, out_wheeze_dir, out_normal_dir, target_sr=TARGET_SR, max_duration=SEGMENT_DURATION):
    """
    Phân tích file annotation .txt của ICBHI 2017:
    Cấu trúc mỗi dòng trong .txt: [start_time, end_time, crackles, wheezes]
    - wheezes == 1: Trích đoạn âm thanh gán nhãn Wheeze (Tiếng rít Hen suyễn)
    - wheezes == 0 and crackles == 0: Trích đoạn gán nhãn Normal (Phổi bình thường)
    """
    os.makedirs(out_wheeze_dir, exist_ok=True)
    os.makedirs(out_normal_dir, exist_ok=True)
    
    txt_files = glob.glob(os.path.join(icbhi_raw_dir, "**/*.txt"), recursive=True)
    print(f"🔍 Tìm thấy {len(txt_files)} file annotations trong ICBHI...")
    
    wheeze_count = 0
    normal_count = 0
    target_samples = int(target_sr * max_duration)
    
    for txt_path in txt_files:
        wav_path = txt_path.replace(".txt", ".wav")
        if not os.path.exists(wav_path):
            continue
            
        try:
            audio, sr = librosa.load(wav_path, sr=target_sr)
            base_name = os.path.splitext(os.path.basename(wav_path))[0]
            
            with open(txt_path, "r") as f:
                lines = f.readlines()
                
            for idx, line in enumerate(lines):
                parts = line.strip().split()
                if len(parts) < 4:
                    continue
                try:
                    start_sec, end_sec = float(parts[0]), float(parts[1])
                    crackles, wheezes = int(parts[2]), int(parts[3])
                except ValueError:
                    continue  # dòng annotation malform
                if end_sec - start_sec < MIN_SEGMENT_SEC:
                    continue  # đoạn quá ngắn

                start_sample = int(start_sec * target_sr)
                end_sample = int(end_sec * target_sr)

                if end_sample <= start_sample or start_sample >= len(audio):
                    continue

                segment = audio[start_sample:end_sample]
                # Fix length về 5.0s (80,000 mẫu)
                segment = librosa.util.fix_length(segment, size=target_samples)
                segment = librosa.util.normalize(segment)

                if wheezes == 1:
                    out_file = os.path.join(out_wheeze_dir, f"rec_{base_name}_seg{idx}_wheeze.wav")
                    sf.write(out_file, segment, target_sr)
                    wheeze_count += 1
                elif wheezes == 0 and crackles == 0:
                    out_file = os.path.join(out_normal_dir, f"rec_{base_name}_seg{idx}_normal.wav")
                    sf.write(out_file, segment, target_sr)
                    normal_count += 1
        except Exception as e:
            print(f"⚠️ Bỏ qua {txt_path}: {e}")
            
    print(f"✅ Trích xuất ICBHI hoàn tất: {wheeze_count} mẫu Wheeze, {normal_count} mẫu Normal.")
    return wheeze_count, normal_count

def extract_coswara_coughs(coswara_raw_dir, out_cough_dir, target_sr=TARGET_SR, max_duration=SEGMENT_DURATION):
    """
    Trích xuất cough files từ Coswara, gắn tiền tố 'rec_' theo bệnh nhân.
    Match nhiều naming convention + extension; nếu vẫn 0 file thì liệt kê TOÀN BỘ file trong path
    để debug tên/extension thực tế.
    """
    patterns = [
        "cough*.wav", "Cough*.wav", "**/cough*.wav", "**/Cough*.wav",
        "cough*.flac", "**/cough*.flac",
        "cough*.mp3", "**/cough*.mp3",
    ]
    cough_files = []
    for pat in patterns:
        cough_files += glob.glob(os.path.join(coswara_raw_dir, pat), recursive=True)
    cough_files = sorted(set(cough_files))
    print(f"🔍 Tìm thấy {len(cough_files)} file cough Coswara...")
    if len(cough_files) == 0:
        all_files = []
        for root, dirs, files in os.walk(coswara_raw_dir):
            dirs[:] = [d for d in dirs if not d.startswith(('.git', '__pycache__'))]
            for f in files:
                all_files.append(os.path.join(root, f))
        from collections import Counter
        ext_count = Counter(os.path.splitext(f)[1].lower() for f in all_files)
        print(f"   (Debug) Tổng {len(all_files)} file (trừ .git):")
        print(f"   (Debug) Phân bố extension: {dict(ext_count.most_common(10))}")
        audio_exts = {'.wav', '.flac', '.mp3', '.ogg', '.m4a'}
        audio_files = [f for f in all_files if os.path.splitext(f)[1].lower() in audio_exts]
        cough_like = [f for f in audio_files if 'cough' in os.path.basename(f).lower()]
        if cough_like:
            print(f"   (Debug) {len(cough_like)} file audio tên chứa 'cough':")
            for f in cough_like[:5]:
                print(f"           {os.path.relpath(f, coswara_raw_dir)}")
        elif audio_files:
            print(f"   (Debug) Không có file 'cough', {len(audio_files)} file audio khác:")
            for f in audio_files[:5]:
                print(f"           {os.path.relpath(f, coswara_raw_dir)}")
        else:
            print(f"   (Debug) Không có file audio — dataset có thể chỉ chứa metadata CSV.")
    count = 0
    target_samples = int(target_sr * max_duration)

    for idx, f in enumerate(cough_files):
        try:
            patient_id = os.path.basename(os.path.dirname(f))
            audio, _ = librosa.load(f, sr=target_sr)
            audio_norm = librosa.util.normalize(librosa.util.fix_length(audio, size=target_samples))
            out_file = os.path.join(out_cough_dir,
                f"rec_Coswara_{patient_id}_{os.path.splitext(os.path.basename(f))[0]}.wav")
            sf.write(out_file, audio_norm, target_sr)
            count += 1
        except Exception as e:
            print(f"⚠️ Bỏ qua {f}: {e}")

    print(f"✅ Trích xuất Coswara hoàn tất: {count} mẫu Cough.")
    return count

if __name__ == "__main__":
    print("Dataset loader module sẵn sàng cho ICBHI và Coswara.")
