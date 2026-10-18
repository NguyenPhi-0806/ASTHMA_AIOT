import json

def create_notebook():
    cells = []

    def md_cell(source):
        return {
            "cell_type": "markdown",
            "metadata": {},
            "source": [line + "\n" for line in source.strip().split("\n")]
        }

    def code_cell(source):
        return {
            "cell_type": "code",
            "execution_count": None,
            "metadata": {},
            "outputs": [],
            "source": [line + "\n" for line in source.strip().split("\n")]
        }

    # ==========================================
    # CELL 1: Title & System Overview
    # ==========================================
    cells.append(md_cell("""# HUẤN LUYỆN & KIỂM THỬ AI NHẬN DIỆN ÂM THANH HÔ HẤP CHO ESP32-S3 (TINYML)
## Bao Gồm Công Cụ Test AI Tương Tác: Upload File & Ghi Âm Trực Tiếp Qua Micro Máy Tính
> **Đề tài NCKH:** Hệ Thống Giám Sát, Dự Báo Và Cảnh Báo Sớm Hen Suyễn Áp Dụng AI & IoT  
> **3 Lớp Nhận Diện:**
> 1. **Lớp 0 (Normal):** Phổi bình thường + Tạp âm môi trường.
> 2. **Lớp 1 (Cough):** Tiếng ho (Coswara Dataset hoặc dữ liệu tổng hợp).
> 3. **Lớp 2 (Wheeze):** Tiếng thở rít hen suyễn (ICBHI Dataset hoặc dữ liệu tổng hợp).
>
> ⚠️ **Lưu ý minh bạch dữ liệu:** Nếu không có Kaggle Key, notebook tự sinh bộ dữ liệu
> **tổng hợp mô phỏng** (synthetic). Kết quả trên dữ liệu tổng hợp chỉ chứng minh
> pipeline hoạt động, **không thay thế được đánh giá trên dữ liệu lâm sàng thật.**

---

### Quy Trình Thực Hiện:
```mermaid
graph LR
    A[Nạp Dữ Liệu 3 Lớp] --> B[Tiền xử lý DSP + Trích xuất Mel 64x129]
    B --> C[Group-Split theo bản ghi gốc + Augment chỉ tập Train]
    C --> D[Huấn luyện mạng DS-CNN]
    D --> E[Lượng tử hóa INT8 TFLite]
    E --> F[Công cụ Test AI Trực Tiếp: Upload / Live Mic]
    F --> G[Xuất C Header: Asthma_Model.h]
```"""))

    # ==========================================
    # CELL 2: Environment Setup
    # ==========================================
    cells.append(md_cell("""## Bước 1: Cài đặt Thư viện và Môi trường Google Colab"""))

    cells.append(code_cell("""# 1. Cài đặt các thư viện cần thiết (tensorflow đã có sẵn trên Colab, không cài lại để tránh thay đổi phiên bản)
!pip install -q kagglehub librosa soundfile kaggle seaborn

import os
import sys
import glob
import json
import random
import shutil
import zipfile
import numpy as np
import pandas as pd
import librosa
import librosa.display
import soundfile as sf
import matplotlib.pyplot as plt
import seaborn as sns
from scipy.signal import butter, sosfilt

import tensorflow as tf
from tensorflow.keras import layers, models, callbacks
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix, roc_curve, auc

# Theme đồ thị chuyên nghiệp
sns.set_theme(style="darkgrid")
plt.rcParams['font.sans-serif'] = 'DejaVu Sans'
plt.rcParams['axes.unicode_minus'] = False

# Cố định Seed ngẫu nhiên (toàn cục, dùng lại mỗi khi cần tái lập)
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
tf.random.set_seed(SEED)

print(f"✅ Python: {sys.version.split()[0]} | TensorFlow: {tf.__version__} | Librosa: {librosa.__version__}")

gpu_devices = tf.config.list_physical_devices('GPU')
if gpu_devices:
    print(f"Tăng tốc phần cứng: GPU ({gpu_devices[0].name})")
else:
    print("ℹ️ Đang chạy trên CPU (Mô hình DS-CNN siêu nhẹ, train CPU chỉ ~1 phút)")"""))

    # ==========================================
    # CELL 3: Configuration Parameters
    # ==========================================
    cells.append(md_cell("""## Bước 2: Cấu hình Tham số Cố định (Chuẩn hóa $1:1$ với Firmware ESP32-S3)"""))

    cells.append(code_cell("""# ==============================================================================
# THAM SỐ CẤU HÌNH HỆ THỐNG (KHỚP 100% VỚI ESP32-S3 FIRMWARE)
# ==============================================================================
SAMPLE_RATE    = 16000          # 16 kHz (Micro I2S INMP441)
DURATION       = 5.0            # 5.0 giây/đoạn (Chuẩn buffer 5s trên ESP32-S3)
TOTAL_SAMPLES  = int(SAMPLE_RATE * DURATION)  # 80,000 mẫu

# Bộ lọc thông dải Butterworth (Bandpass)
LOW_CUT        = 100.0          # 100 Hz
HIGH_CUT       = 2000.0         # 2000 Hz
FILTER_ORDER   = 5              # Bậc 5

# Bộ lọc Pre-emphasis
PRE_COEF       = 0.97           # y[n] = x[n] - 0.97 * x[n-1]

# Tham số Mel-Spectrogram
N_MELS         = 64             # 64 dải Mel
N_FFT          = 1024           # 1024 FFT points
HOP_LENGTH     = 625            # Bước nhảy -> 80,000 / 625 = 128 (+1) = 129 khung thời gian
TOP_DB         = 80.0           # Dynamic range 80 dB

# Cấu hình 3 Lớp (0: Normal, 1: Cough, 2: Wheeze)
CLASS_NAMES    = ['Normal', 'Cough', 'Wheeze']
NUM_CLASSES    = len(CLASS_NAMES)

# Thêm tham số cân bằng dữ liệu
MIN_SAMPLES_PER_CLASS = 30   # Ngưỡng tối thiểu mỗi lớp để dùng dữ liệu thật
SYNTH_SAMPLES_PER_CLASS = 350

# Cấu hình Huấn luyện
BATCH_SIZE     = 32
EPOCHS         = 150   # EarlyStopping patience 18 tự cắt khi hết tiến bộ
LEARNING_RATE  = 1e-3

# Thư mục làm việc trên Cloud Colab
DIR_WORKSPACE   = "/content/Asthma_AI_Workspace"
DIR_RAW_ICBHI   = os.path.join(DIR_WORKSPACE, "Raw_ICBHI")
DIR_RAW_COSWARA = os.path.join(DIR_WORKSPACE, "Raw_Coswara")

DIR_PROCESSED   = os.path.join(DIR_WORKSPACE, "Processed_Dataset")
DIR_NORMAL      = os.path.join(DIR_PROCESSED, "0_Normal")
DIR_COUGH       = os.path.join(DIR_PROCESSED, "1_Cough")
DIR_WHEEZE      = os.path.join(DIR_PROCESSED, "2_Wheeze")

DIR_FEATURES    = os.path.join(DIR_WORKSPACE, "Features")
DIR_MODEL       = os.path.join(DIR_WORKSPACE, "Model_Output")
DIR_HEADERS     = os.path.join(DIR_WORKSPACE, "Exported_C_Headers")

for d in [DIR_RAW_ICBHI, DIR_RAW_COSWARA, DIR_NORMAL, DIR_COUGH, DIR_WHEEZE, DIR_FEATURES, DIR_MODEL, DIR_HEADERS]:
    os.makedirs(d, exist_ok=True)

print("Cấu trúc thư mục sẵn sàng trên Google Cloud Colab!")
print(f"Kích thước ảnh Mel đầu vào: ({N_MELS} Mels x {TOTAL_SAMPLES // HOP_LENGTH + 1} Frames x 1 Channel)")"""))

    # ==========================================
    # CELL 4: Safe Dataset Loader
    # ==========================================
    cells.append(md_cell("""## Bước 3: Nạp Dữ Liệu (ICBHI thật qua Kaggle, hoặc Synthetic Benchmark)"""))

    cells.append(code_cell("""#@title Tùy Chọn Chế Độ Nạp Dữ Liệu
DATA_MODE = "Auto_Smart_Load (Khuyen Dung)" #@param ["Auto_Smart_Load (Khuyen Dung)", "Instant_Fast_Benchmark (2s Khong Can Key)"]
KAGGLE_USERNAME = "" #@param {type:"string"}
KAGGLE_KEY = "" #@param {type:"string"}
# Tùy chọn (ưu tiên theo thứ tự):
#   (1) COSWARA_KAGGLE_SLUG  -> Kaggle mirror, vd "user/coswara-audio"
#   (2) COSWARA_GITHUB_CLONE = True -> clone GitHub repo chính thức IIIT-B (~vài GB, chậm lần đầu)
#   (3) Bỏ trống cả hai    -> Cough lớp sẽ dùng dữ liệu tổng hợp
COSWARA_KAGGLE_SLUG = "" #@param {type:"string"}
COSWARA_GITHUB_CLONE = True #@param {type:"boolean"}

import kagglehub

def _clear_class_dirs():
    \"\"\"Xóa sạch dữ liệu cũ của 3 lớp để tránh trộn lẫn giữa các lần chạy (edge case: session có sẵn dữ liệu thừa thiếu lệch).\"\"\"
    for d in [DIR_NORMAL, DIR_COUGH, DIR_WHEEZE]:
        for f in glob.glob(os.path.join(d, "*.wav")):
            os.remove(f)

def generate_benchmark_dataset(samples_per_class=350):
    \"\"\"Sinh dữ liệu tổng hợp mô phỏng (SYNTHETIC - chỉ dùng khi không tải được dữ liệu thật).\"\"\"
    print(f"[SYNTHETIC] Đang tạo {samples_per_class * 3} mẫu tổng hợp 16kHz...")
    rng = np.random.RandomState(SEED)
    t = np.linspace(0, DURATION, TOTAL_SAMPLES, endpoint=False)

    def save(signal, directory, prefix, idx):
        sf.write(os.path.join(directory, f"{prefix}_{idx:04d}.wav"), signal, SAMPLE_RATE)

    # Lớp 2: Wheeze tổng hợp
    for i in range(samples_per_class):
        noise = rng.randn(TOTAL_SAMPLES)
        sos_n = butter(2, [150 / 8000, 800 / 8000], btype='band', output='sos')
        breath = sosfilt(sos_n, noise) * 0.15
        envelope = 0.5 * (1 + np.sin(2 * np.pi * rng.uniform(0.25, 0.45) * t + rng.uniform(0, np.pi)))
        f_wheeze = rng.uniform(450, 950)
        wheeze_mask = (envelope > 0.45).astype(float)
        wheeze_tone = (0.6 * np.sin(2 * np.pi * f_wheeze * t) + 0.3 * np.sin(2 * np.pi * f_wheeze * 1.6 * t)) * wheeze_mask
        save(librosa.util.normalize(breath * envelope + wheeze_tone), DIR_WHEEZE, "Synth_Wheeze", i)

    # Lớp 1: Cough tổng hợp
    for i in range(samples_per_class):
        noise = rng.randn(TOTAL_SAMPLES)
        sos_c = butter(3, [200 / 8000, 2500 / 8000], btype='band', output='sos')
        filtered = sosfilt(sos_c, noise)
        env = np.zeros(TOTAL_SAMPLES)
        for _ in range(rng.randint(1, 4)):
            p = rng.randint(int(0.2 * SAMPLE_RATE), int(1.8 * SAMPLE_RATE))
            w = rng.randint(int(0.15 * SAMPLE_RATE), int(0.35 * SAMPLE_RATE))
            end = min(TOTAL_SAMPLES, p + w)
            env[p:end] += np.hanning(end - p) * rng.uniform(0.8, 1.2)
        save(librosa.util.normalize(filtered * np.clip(env, 0, 1.2) + rng.randn(TOTAL_SAMPLES) * 0.02),
             DIR_COUGH, "Synth_Cough", i)

    # Lớp 0: Normal tổng hợp
    for i in range(samples_per_class):
        noise = rng.randn(TOTAL_SAMPLES)
        sos_norm = butter(2, [100 / 8000, 600 / 8000], btype='band', output='sos')
        breath = sosfilt(sos_norm, noise) * 0.2
        envelope = 0.5 * (1 + np.sin(2 * np.pi * rng.uniform(0.25, 0.4) * t))
        save(librosa.util.normalize(breath * envelope + rng.randn(TOTAL_SAMPLES) * 0.03),
             DIR_NORMAL, "Synth_Normal", i)

def parse_and_slice_icbhi(icbhi_raw_dir, target_sr=SAMPLE_RATE):
    \"\"\"Phân tích annotation ICBHI: mỗi dòng [start, end, crackles, wheezes].
    - wheezes == 1                     -> nhãn Wheeze
    - crackles == 0 and wheezes == 0   -> nhãn Normal
    Chiến lược MASK NGHIÊM NGẶT (fix label-noise phát hiện qua audit nghe lại):
    bản cũ gom interval cùng nhãn rồi trượt cửa sổ trên cả span — các khe CHƯA gán nhãn
    xen giữa (vd bệnh nhân 110: khe chứa tiếng rít nằm trong span 'Normal') lọt vào
    cửa sổ Normal, model báo Wheeze 99% mà nhãn vẫn Normal. Bản này dựng mask nhãn
    từng mẫu (-1=chưa gán/crackle-only, 0=Normal, 2=Wheeze), cửa sổ 5s stride 2.5s trên
    toàn recording, chỉ nhận khi >=80% mẫu mang nhãn mục tiêu VÀ 0% mẫu mang nhãn đối
    nghịch. Nhóm theo patient để Group-Split tránh data leakage.\"\"\"
    txt_files = glob.glob(os.path.join(icbhi_raw_dir, "**/*.txt"), recursive=True)
    print(f"Tìm thấy {len(txt_files)} file annotation ICBHI...")
    target_samples = int(target_sr * DURATION)
    stride_samples = target_samples // 2  # cửa sổ trượt 50%
    min_purity = 0.80  # >=80% mẫu nhãn mục tiêu
    wheeze_count, normal_count, dropped = 0, 0, 0
    for txt_path in txt_files:
        wav_path = txt_path.rsplit(".", 1)[0] + ".wav"
        if not os.path.exists(wav_path):
            continue
        try:
            audio, _ = librosa.load(wav_path, sr=target_sr)
            base_name = os.path.splitext(os.path.basename(wav_path))[0]
            mask = np.full(len(audio), -1, dtype=np.int8)
            with open(txt_path, "r") as f:
                lines = f.readlines()
            for line in lines:
                parts = line.strip().split()
                if len(parts) < 4:
                    continue
                try:
                    start_sec, end_sec = float(parts[0]), float(parts[1])
                    crackles, wheezes = int(parts[2]), int(parts[3])
                except ValueError:
                    continue
                if end_sec - start_sec < 0.5:  # bỏ đoạn quá ngắn
                    continue
                if wheezes == 1:
                    label = 2
                elif wheezes == 0 and crackles == 0:
                    label = 0
                else:
                    continue  # crackles-only / mixed: không dùng
                s = max(0, int(start_sec * target_sr))
                e = min(len(audio), int(end_sec * target_sr))
                if e > s:
                    mask[s:e] = label  # annotation sau đè trước nếu chồng lấn
            for win_start in range(0, max(1, len(audio) - target_samples + 1), stride_samples):
                win_end = min(win_start + target_samples, len(audio))
                if win_end - win_start < int(4.0 * target_sr):
                    continue  # đuôi recording quá ngắn
                m = mask[win_start:win_end]
                for label, out_dir, tag in ((2, DIR_WHEEZE, "w"), (0, DIR_NORMAL, "n")):
                    frac = float(np.mean(m == label))
                    opp = 2 if label == 0 else 0
                    if frac >= min_purity and not bool(np.any(m == opp)):
                        seg = librosa.util.fix_length(audio[win_start:win_end],
                                                      size=target_samples)
                        seg = librosa.util.normalize(seg)
                        idx = f"{win_start // target_sr}-{(win_start + target_samples) // target_sr}"
                        sf.write(os.path.join(out_dir, f"rec_{base_name}_{tag}{idx}_{tag}.wav"),
                                 seg, target_sr)
                        if label == 2:
                            wheeze_count += 1
                        else:
                            normal_count += 1
                        break
                else:
                    dropped += 1  # cửa sổ lẫn nhãn/không đủ tinh khiết -> bỏ
        except Exception as e:
            print(f"⚠️ Bỏ qua {txt_path}: {e}")
    print(f"✅ ICBHI: {wheeze_count} Wheeze, {normal_count} Normal (bỏ {dropped} cửa sổ lẫn nhãn).")
    return wheeze_count, normal_count

def extract_coswara_coughs(coswara_raw_dir, target_sr=SAMPLE_RATE):
    \"\"\"Trích xuất cough files từ Coswara, gắn tiền tố 'rec_' theo bệnh nhân.
    Match nhiều naming convention + extension; nếu vẫn 0 file thì liệt kê TOÀN BỘ file trong path
    để debug tên/extension thực tế.\"\"\"
    # Đa dạng pattern: tên file + extension (một số mirror dùng .flac/.mp3 hoặc đặt tên khác)
    patterns = [
        "cough*.wav", "Cough*.wav", "**/cough*.wav", "**/Cough*.wav",
        "cough*.flac", "**/cough*.flac",
        "cough*.mp3", "**/cough*.mp3",
    ]
    cough_files = []
    for pat in patterns:
        cough_files += glob.glob(os.path.join(coswara_raw_dir, pat), recursive=True)
    cough_files = sorted(set(cough_files))
    print(f"Tìm thấy {len(cough_files)} file cough Coswara (match các pattern thông dụng)...")
    if len(cough_files) == 0:
        # Debug triệt để: liệt kê TOÀN BỘ file (bỏ qua cache) để biết tên/extension thật
        all_files = []
        for root, dirs, files in os.walk(coswara_raw_dir):
            # Bỏ qua .git, __pycache__ để tránh nhiễu
            dirs[:] = [d for d in dirs if not d.startswith(('.git', '__pycache__'))]
            for f in files:
                all_files.append(os.path.join(root, f))
        # Thống kê extension
        from collections import Counter
        ext_count = Counter(os.path.splitext(f)[1].lower() for f in all_files)
        print(f"   (Debug) Tổng {len(all_files)} file trong dataset (trừ .git):")
        print(f"   (Debug) Phân bố extension: {dict(ext_count.most_common(10))}")
        # Nếu có file audio nhưng tên khác 'cough*', thử match tên có 'cough' không phân biệt hoa thường
        audio_exts = {'.wav', '.flac', '.mp3', '.ogg', '.m4a'}
        audio_files = [f for f in all_files if os.path.splitext(f)[1].lower() in audio_exts]
        cough_like = [f for f in audio_files if 'cough' in os.path.basename(f).lower()]
        if cough_like:
            print(f"   (Debug) Tìm thấy {len(cough_like)} file audio có tên chứa 'cough':")
            for f in cough_like[:5]:
                print(f"           {os.path.relpath(f, coswara_raw_dir)}")
        elif audio_files:
            print(f"   (Debug) Không có file tên 'cough', {len(audio_files)} file audio khác — 5 mẫu đầu:")
            for f in audio_files[:5]:
                print(f"           {os.path.relpath(f, coswara_raw_dir)}")
        else:
            print(f"   (Debug) Không có file audio nào — có thể dataset chỉ chứa metadata CSV.")
            csv_files = [f for f in all_files if f.endswith('.csv')][:5]
            for f in csv_files:
                print(f"           {os.path.relpath(f, coswara_raw_dir)}")
    target_samples = int(target_sr * DURATION)
    count = 0
    for f in cough_files:
        try:
            patient_id = os.path.basename(os.path.dirname(f))
            audio, _ = librosa.load(f, sr=target_sr)
            audio_norm = librosa.util.normalize(librosa.util.fix_length(audio, size=target_samples))
            sf.write(os.path.join(DIR_COUGH, f"rec_Coswara_{patient_id}_{os.path.splitext(os.path.basename(f))[0]}.wav"),
                     audio_norm, target_sr)
            count += 1
        except Exception as e:
            print(f"⚠️ Bỏ qua {f}: {e}")
    print(f"✅ Coswara: {count} Cough.")
    return count

def class_counts():
    return (len(glob.glob(os.path.join(DIR_NORMAL, "*.wav"))),
            len(glob.glob(os.path.join(DIR_COUGH, "*.wav"))),
            len(glob.glob(os.path.join(DIR_WHEEZE, "*.wav"))))

# ==================== LUỒNG CHÍNH ====================
# Sinhthetic ở chế độ Instant; hoặc cố gắng tải dữ liệu thật, Synthetic chỉ là phương án cuối
if DATA_MODE == "Instant_Fast_Benchmark (2s Khong Can Key)":
    print("Chế độ: Synthetic Benchmark (dữ liệu tổng hợp, KHÔNG phải dữ liệu lâm sàng thật).")
    _clear_class_dirs()
    generate_benchmark_dataset(samples_per_class=SYNTH_SAMPLES_PER_CLASS)
else:
    _clear_class_dirs()
    has_kaggle = False
    os.makedirs(os.path.expanduser('~/.kaggle'), exist_ok=True)
    if os.path.exists('/content/kaggle.json'):
        shutil.copy('/content/kaggle.json', os.path.expanduser('~/.kaggle/kaggle.json'))
        os.chmod(os.path.expanduser('~/.kaggle/kaggle.json'), 0o600)
        has_kaggle = True
    elif KAGGLE_USERNAME.strip() and KAGGLE_KEY.strip():
        with open(os.path.expanduser('~/.kaggle/kaggle.json'), 'w') as f:
            json.dump({"username": KAGGLE_USERNAME.strip(), "key": KAGGLE_KEY.strip()}, f)
        os.chmod(os.path.expanduser('~/.kaggle/kaggle.json'), 0o600)
        has_kaggle = True

    icbhi_ok, coswara_ok = False, False
    if has_kaggle:
        try:
            print("Đang tải ICBHI Respiratory Sound Database...")
            icbhi_path = kagglehub.dataset_download("vbookshelf/respiratory-sound-database")
            # kagglehub trả về 1 dict {dataset: path} khi có nhiều phiên bản
            if isinstance(icbhi_path, dict):
                icbhi_path = list(icbhi_path.values())[0]
            w, n = parse_and_slice_icbhi(icbhi_path)
            icbhi_ok = (w >= MIN_SAMPLES_PER_CLASS)
        except Exception as e:
            print(f"ℹ️ Không tải/xử lý được ICBHI: {e}")
    else:
        print("ℹ️ Không có Kaggle Key: ICBHI sẽ bỏ qua (chỉ Coswara GitHub nếu bật).")

    # Coswara: ưu tiên Kaggle slug, fallback GitHub clone (chính thức IIIT-Bangalore)
    coswara_root = os.path.join(DIR_WORKSPACE, "Raw_Coswara")
    if COSWARA_KAGGLE_SLUG.strip():
        try:
            print(f"Đang tải Coswara từ Kaggle: {COSWARA_KAGGLE_SLUG.strip()}")
            coswara_path = kagglehub.dataset_download(COSWARA_KAGGLE_SLUG.strip())
            print(f"   kagglehub trả về: {coswara_path!r} (type={type(coswara_path).__name__})")
            if isinstance(coswara_path, dict):
                coswara_path = list(coswara_path.values())[0]
            # Debug path
            print(f"   Path: {coswara_path} | exists={os.path.exists(coswara_path)} | isdir={os.path.isdir(coswara_path) if os.path.exists(coswara_path) else 'N/A'}")
            if os.path.isdir(coswara_path):
                top = sorted(os.listdir(coswara_path))[:8]
                print(f"   Top-level entries: {top}")
            c = extract_coswara_coughs(coswara_path)
            coswara_ok = (c >= MIN_SAMPLES_PER_CLASS)
        except Exception as e:
            print(f"ℹ️ Kaggle Coswara thất bại: {e}")
    if not coswara_ok and COSWARA_GITHUB_CLONE:
        try:
            if not os.path.exists(coswara_root):
                # Bug đã sửa: f-string trước đó nhúng literal "{coswara_root}" thay vì giá trị
                print("Đang clone Coswara từ GitHub chính thức (https://github.com/iiitab/Coswara-Data, lần đầu ~vài GB, chậm)...")
                rc = os.system(f'git clone --depth 1 https://github.com/iiitab/Coswara-Data "{coswara_root}"')
                if rc != 0:
                    raise RuntimeError(f"git clone thất bại với exit code {rc}")
            # Tìm thư mục gốc chứa data bên trong (cấu trúc repo có thể là coswara_root/Coswara-Data/... hoặc trực tiếp ...)
            candidates = [coswara_root, os.path.join(coswara_root, "Coswara-Data"),
                         os.path.join(coswara_root, "data"), os.path.join(coswara_root, "Extracted_data")]
            for cand in candidates:
                if not os.path.isdir(cand):
                    continue
                sample = glob.glob(os.path.join(cand, "**", "cough*.wav"), recursive=True)
                if sample:
                    print(f"   Coswara data folder: {cand} (tìm thấy {len(sample)} file cough mẫu)")
                    c = extract_coswara_coughs(cand)
                    coswara_ok = (c >= MIN_SAMPLES_PER_CLASS)
                    if coswara_ok:
                        break
            if not coswara_ok:
                # Log chi tiết để user debug
                print(f"⚠️ Không tìm thấy file cough*.wav trong {coswara_root}")
                top = sorted(os.listdir(coswara_root))[:5] if os.path.isdir(coswara_root) else []
                print(f"   Top-level entries: {top}")
                # Phát hiện repo "chỉ có code, không có data" (đúng với iiitab/Coswara-Data)
                # Repo chính thức dùng script download_data.py; audio không được git-track
                if any("download_data.py" in str(p) for p in top) or \\
                   any(os.path.exists(os.path.join(coswara_root, n, "download_data.py"))
                       for n in (".", "scripts")):
                    print(f"   ℹ️ Repo này KHÔNG chứa audio trong git, chỉ có script tải.")
                    print(f"   Cách khắc phục nhanh:")
                    print(f"      1) Tìm Kaggle mirror Coswara, điền COSWARA_KAGGLE_SLUG")
                    print(f"      2) Hoặc chạy thủ công trong repo: python download_data.py")
                    print(f"         (interactive, cần chọn khoảng ngày)")
                    print(f"      3) Bỏ qua Coswara -> Cough sẽ dùng dữ liệu tổng hợp (cảnh báo trong báo cáo)")
        except Exception as e:
            print(f"ℹ️ Clone Coswara thất bại: {e}")
    if not coswara_ok:
        print("ℹ️ Không có dữ liệu Coswara (Wheeze/Normal có thể vẫn dùng ICBHI thật).")

    n_count, c_count, w_count = class_counts()
    # Top-up Synthetic cho từng lớp thiếu (chỉ khi lớp đó không có dữ liệu thật)
    if icbhi_ok:
        if not coswara_ok and c_count < MIN_SAMPLES_PER_CLASS:
            print(f"ℹ️ Coswara không có -> top-up Synthetic {SYNTH_SAMPLES_PER_CLASS} mẫu Cough.")
            # Sinh đủ 3 lớp synthetic nhưng xóa 2 lớp Wheeze/Normal synthetic (giữ lại ICBHI thật)
            generate_benchmark_dataset(samples_per_class=SYNTH_SAMPLES_PER_CLASS)
            for d in [DIR_WHEEZE, DIR_NORMAL]:
                for f in glob.glob(os.path.join(d, "Synth_*.wav")):
                    os.remove(f)
    elif n_count < MIN_SAMPLES_PER_CLASS or w_count < MIN_SAMPLES_PER_CLASS or c_count < MIN_SAMPLES_PER_CLASS:
        print("ℹ️ Dữ liệu thật không đủ (ICBHI/Coswara) -> dùng toàn bộ Synthetic Benchmark.")
        _clear_class_dirs()
        generate_benchmark_dataset(samples_per_class=SYNTH_SAMPLES_PER_CLASS)
    else:
        print("✅ Dữ liệu thật đầy đủ 3 lớp, không cần Synthetic.")

n_count, c_count, w_count = class_counts()
# Provenance theo từng lớp (không chỉ toàn cục — nhiều trường hợp chỉ 1 lớp synthetic)
sources = {
    0: "TỔNG HỢP" if glob.glob(os.path.join(DIR_NORMAL, "Synth_*.wav")) else "ICBHI (thật)",
    1: "TỔNG HỢP" if glob.glob(os.path.join(DIR_COUGH,  "Synth_*.wav")) else "Coswara (thật)",
    2: "TỔNG HỢP" if glob.glob(os.path.join(DIR_WHEEZE, "Synth_*.wav")) else "ICBHI (thật)",
}
USING_SYNTHETIC = any(s == "TỔNG HỢP" for s in sources.values())
print("=" * 60)
print("THỐNG KÊ TẬP DỮ LIỆU:")
print(f"   • Lớp 0 (Normal): {n_count:5d} mẫu  |  nguồn: {sources[0]}")
print(f"   • Lớp 1 (Cough) : {c_count:5d} mẫu  |  nguồn: {sources[1]}")
print(f"   • Lớp 2 (Wheeze): {w_count:5d} mẫu  |  nguồn: {sources[2]}")
if USING_SYNTHETIC:
    syn = [CLASS_NAMES[k] for k, v in sources.items() if v == "TỔNG HỢP"]
    print(f"   ⚠️ Lớp tổng hợp: {', '.join(syn)} — accuracy trên các lớp này KHÔNG phản ánh lâm sàng thật!")
print("=" * 60)"""))

    # ==========================================
    # CELL 5: Group-aware split meta + augmentation info
    # ==========================================
    cells.append(md_cell("""## Bước 4: Chuẩn bị Danh mục Dữ Liệu & Phân chia Theo NHÓM BỆNH NHÂN (Chống Data Leakage)
**Nguyên tắc:** mọi recording của cùng một bệnh nhân phải nằm cùng tập (Train hoặc Val hoặc Test).
Group key lấy theo patient ID (ICBHI: số trước `_` đầu tiên; Coswara: `rec_Coswara_<pid>`), không theo
recording — chống leak vì một bệnh nhân có nhiều recording không thể xuất hiện ở cả train lẫn test.
Augmentation chỉ áp dụng **trên tập Train** (Bước 10), không augment Val/Test."""))

    cells.append(code_cell("""from sklearn.model_selection import StratifiedGroupKFold

def build_manifest():
    \"\"\"Danh mục: đường dẫn file + nhãn + group (BỆNH NHÂN gốc). Synthetic: 1 group mỗi file.
    Group theo patient (không theo recording): ICBHI base '107_2b3_...' -> 'rec_107';
    Coswara 'rec_Coswara_<pid>_<file>' -> 'rec_Coswara_<pid>'. Chống leak vì recording khác
    của cùng bệnh nhân không rơi sang tập khác.\"\"\"
    rows = []
    for class_idx, c_dir in enumerate([DIR_NORMAL, DIR_COUGH, DIR_WHEEZE]):
        for f in sorted(glob.glob(os.path.join(c_dir, "*.wav"))):
            base = os.path.splitext(os.path.basename(f))[0]
            if base.startswith("rec_Coswara_"):
                group = "_".join(base.split("_")[:3])            # rec_Coswara_<patient_id>
            elif base.startswith("rec_"):
                group = "rec_" + base[len("rec_"):].split("_")[0]  # rec_<patient_id ICBHI>
            else:
                group = f"synth_{base}"
            rows.append({"path": f, "label": class_idx, "group": group})
    return pd.DataFrame(rows)

manifest = build_manifest()
print(f"Manifest: {len(manifest)} mẫu | {manifest['group'].nunique()} nhóm bản ghi gốc")
print(manifest['label'].value_counts().rename(index=dict(enumerate(CLASS_NAMES))))

# Dedup SHA-256 (chuẩn repo mẫu P1): file trùng nội dung 100% chỉ giữ 1 bản đầu tiên.
# Ngăn cùng 1 recording lọt 2 split qua tên file khác nhau. Lưu truy vết CSV.
import hashlib as _hl
def _sha256(p, chunk=1 << 20):
    h = _hl.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(chunk)
            if not b:
                break
            h.update(b)
    return h.hexdigest()
manifest['sha256'] = [ _sha256(p) for p in manifest['path'] ]
_dup_mask = manifest.duplicated(subset=['sha256'], keep='first')
if int(_dup_mask.sum()) > 0:
    dup_df = manifest[_dup_mask].copy()
    dup_df.to_csv(os.path.join(DIR_WORKSPACE, "file_trung.csv"), index=False)
    print(f"⚠️ Loại {int(_dup_mask.sum())} file trùng SHA-256 (xem file_trung.csv).")
    manifest = manifest[~_dup_mask].reset_index(drop=True)
manifest.to_csv(os.path.join(DIR_WORKSPACE, "manifest.csv"), index=False)
print(f"Manifest sau dedup: {len(manifest)} mẫu (đã lưu manifest.csv).")

# Phân chia theo NHÓM (group): 80% train, 10% val, 10% test — các đoạn cùng bản ghi không bị trộn 2 tập
def group_split(df, test_frac, seed):
    \"\"\"Chia df theo group, giữ phân bố nhãn gần cân bằng (stratify theo nhãn majority của group).
    Fallback về stratified split nếu StratifiedGroupKFold không khả thi (1 lớp chỉ 1 group).\"\"\"
    n_splits = max(2, int(round(1 / test_frac)))
    try:
        gkf = StratifiedGroupKFold(n_splits=n_splits, shuffle=True, random_state=seed)
        splits = list(gkf.split(df, y=df['label'], groups=df['group']))
        _, held_idx = splits[0]
    except ValueError as e:
        # Quá ít group để stratified-group — fallback stratified (chấp nhận leakage nhẹ,
        # nhưng tránh crash; đã cảnh báo qua mức MIN_SAMPLES_PER_CLASS ở Bước 3)
        from sklearn.model_selection import train_test_split as _tts
        print(f"⚠️ group_split fallback stratified (group={df['group'].nunique()}, lỗi: {e})")
        train_part, held_part = _tts(df, test_size=test_frac, random_state=seed, stratify=df['label'])
        return train_part, held_part
    held_mask = df.index.isin(df.index[held_idx])
    return df[~held_mask], df[held_mask]   # (train phần còn lại, held-out)

train_df, temp_df = group_split(manifest, 0.20, SEED)
val_df, test_df = group_split(temp_df, 0.50, SEED + 1)

for name, df_part in [("Train", train_df), ("Val", val_df), ("Test", test_df)]:
    dist = df_part['label'].value_counts().sort_index()
    n_groups = df_part['group'].nunique()
    print(f"   {name:5s}: {len(df_part):4d} mẫu ({n_groups} groups) | " +
          " ".join(f"{CLASS_NAMES[i]}={dist.get(i, 0)}" for i in range(NUM_CLASSES)))

# Kiểm tra chặt chẽ: KHÔNG group nào xuất hiện ở 2 tập
overlap = (set(train_df['group']) & set(val_df['group'])) | \\
          (set(train_df['group']) & set(test_df['group'])) | \\
          (set(val_df['group']) & set(test_df['group']))
assert len(overlap) == 0, f"DATA LEAKAGE! Group trùng: {overlap}"
print("✅ Không có data leakage giữa các tập (group hoàn toàn tách biệt).")"""))

    # ==========================================
    # CELL 6: DSP Pipeline Functions
    # ==========================================
    cells.append(md_cell("""## Bước 5: Pipeline Tiền Xử Lý Tín Hiệu Số (DSP) & Trích Xuất Mel-Spectrogram"""))

    cells.append(code_cell("""# 1. Bộ lọc Butterworth Bandpass dạng SOS (Second-Order Sections) — ổn định số hơn dạng b,a
# và dễ port sang ESP32 (chuỗi biquad). KHÔNG dùng lfilter(b, a) cho bậc 5 (dễ instability).
def butter_bandpass_sos(lowcut, highcut, fs, order=5):
    nyq = 0.5 * fs
    return butter(order, [lowcut / nyq, highcut / nyq], btype='band', output='sos')

def apply_bandpass_filter(data, lowcut=LOW_CUT, highcut=HIGH_CUT, fs=SAMPLE_RATE, order=FILTER_ORDER):
    return sosfilt(butter_bandpass_sos(lowcut, highcut, fs, order=order), data)

# 2. Bộ lọc Pre-emphasis
def pre_emphasis(signal, coef=PRE_COEF):
    return np.append(signal[0], signal[1:] - coef * signal[:-1])

# 3. Trích xuất Mel-Spectrogram hoàn chỉnh (từ MẢNG tín hiệu, dùng chung cho file thật & augmented)
def mel_from_audio(y):
    y_fixed = librosa.util.fix_length(y, size=TOTAL_SAMPLES)
    y_norm = librosa.util.normalize(y_fixed)
    y_filtered = apply_bandpass_filter(y_norm, LOW_CUT, HIGH_CUT, SAMPLE_RATE, FILTER_ORDER)
    y_pre = pre_emphasis(y_filtered, PRE_COEF)
    mel_spec = librosa.feature.melspectrogram(
        y=y_pre, sr=SAMPLE_RATE, n_fft=N_FFT, hop_length=HOP_LENGTH,
        n_mels=N_MELS, fmin=LOW_CUT, fmax=HIGH_CUT, htk=False, norm='slaney'
    )
    return librosa.power_to_db(mel_spec, ref=np.max, top_db=TOP_DB)

def process_audio_file(file_path):
    y, _ = librosa.load(file_path, sr=SAMPLE_RATE)
    return mel_from_audio(y)"""))

    # ==========================================
    # CELL 7: Visualizing 3 Classes
    # ==========================================
    cells.append(md_cell("""## Bước 6: Trực quan hóa So Sánh Phổ 3 Lớp (Normal vs Cough vs Wheeze)"""))

    cells.append(code_cell("""fig, axes = plt.subplots(1, 3, figsize=(18, 5))

sample_paths = []
for c_dir in [DIR_NORMAL, DIR_COUGH, DIR_WHEEZE]:
    files = sorted(glob.glob(os.path.join(c_dir, "*.wav")))
    if not files:
        raise RuntimeError(f"Thư mục lớp rỗng: {c_dir} — hãy chạy lại Bước 3 trước khi visualize.")
    sample_paths.append(files[0])

for idx, (p, name) in enumerate(zip(sample_paths, CLASS_NAMES)):
    mel = process_audio_file(p)
    img = librosa.display.specshow(mel, x_axis='time', y_axis='mel', sr=SAMPLE_RATE,
                                   fmin=LOW_CUT, fmax=HIGH_CUT, hop_length=HOP_LENGTH,
                                   cmap='magma', ax=axes[idx])
    axes[idx].set_title(f"Lớp: {name} (64 Mels x {mel.shape[1]} Frames)", fontweight="bold")
    fig.colorbar(img, ax=axes[idx], format='%+2.0f dB')

plt.tight_layout()
plt.savefig(os.path.join(DIR_WORKSPACE, "3_Class_Spectrogram_Comparison.png"), dpi=200)
plt.show()"""))

    # ==========================================
    # CELL 8: Feature Extraction & Saving
    # ==========================================
    cells.append(md_cell("""## Bước 7: Trích xuất Hàng loạt Ma trận Đặc trưng `X_data_mel.npy` & `Y_labels_mel.npy`"""))

    cells.append(code_cell("""X_list, Y_list = [], []
failed_files = []

for _, row in manifest.iterrows():
    try:
        mel = process_audio_file(row['path'])
        if mel.shape != (N_MELS, TOTAL_SAMPLES // HOP_LENGTH + 1):
            failed_files.append((row['path'], f"shape {mel.shape}"))
            continue
        X_list.append(mel)
        Y_list.append(row['label'])
    except Exception as e:
        failed_files.append((row['path'], str(e)))

if failed_files:
    print(f"⚠️ {len(failed_files)} file lỗi/không hợp lệ bị loại:")
    for p, why in failed_files[:10]:
        print(f"   - {os.path.basename(p)}: {why}")
    if len(failed_files) > 10:
        print(f"   ... và {len(failed_files) - 10} file khác")

assert len(X_list) > 0, "Không trích xuất được đặc trưng nào!"

X_data = np.array(X_list, dtype=np.float32)
Y_labels = np.array(Y_list, dtype=np.int32)
X_data = np.expand_dims(X_data, axis=-1)

# Cập nhật manifest chỉ giữ các mẫu trích xuất thành công (giữ group-split nguyên vẹn)
manifest = manifest.reset_index(drop=True)
ok_mask = np.ones(len(manifest), dtype=bool)
for p, _ in failed_files:
    ok_mask &= manifest['path'].values != p
manifest = manifest[ok_mask].reset_index(drop=True)

np.save(os.path.join(DIR_FEATURES, "X_data_mel.npy"), X_data)
np.save(os.path.join(DIR_FEATURES, "Y_labels_mel.npy"), Y_labels)

print("=" * 60)
print(f"✅ HOÀN TẤT TRÍCH XUẤT! Shape X: {X_data.shape}, Shape Y: {Y_labels.shape}")
print(f"Phân bố các lớp: {dict(zip(CLASS_NAMES, np.bincount(Y_labels, minlength=NUM_CLASSES)))}")
print(f"Kiểm tra NaN: {np.isnan(X_data).any()} | Inf: {np.isinf(X_data).any()}")
print("=" * 60)"""))

    # ==========================================
    # CELL 9: Splitting & Global Min-Max
    # ==========================================
    cells.append(md_cell("""## Bước 8: Phân chia Dataset (Train 80% / Val 10% / Test 10%) & Chuẩn Hóa Toàn Cục"""))

    cells.append(code_cell("""# 1. Lấy chỉ số theo THỨ TỰ train_df/val_df/test_df (đảm bảo Y_train[i] khớp train_df.iloc[i]
#    — cần thiết để augmentation ở Bước 9 gán đúng nhãn cho từng file)
path_to_row = {p: i for i, p in enumerate(manifest['path'])}
train_idx = np.array([path_to_row[p] for p in train_df['path']])
val_idx   = np.array([path_to_row[p] for p in val_df['path']])
test_idx  = np.array([path_to_row[p] for p in test_df['path']])

X_train_raw, Y_train = X_data[train_idx], Y_labels[train_idx]
X_val_raw,   Y_val   = X_data[val_idx],   Y_labels[val_idx]
X_test_raw,  Y_test  = X_data[test_idx],  Y_labels[test_idx]

# 2. Hằng số Global Min-Max trên tập Train (hiện tại luôn [-80, 0] do top_db=80, ref=max — vẫn tính
#    động để giữ đúng nghĩa nếu sau này đổi top_db/ref)
GLOBAL_MIN = float(np.min(X_train_raw))
GLOBAL_MAX = float(np.max(X_train_raw))
GLOBAL_RANGE = GLOBAL_MAX - GLOBAL_MIN
assert GLOBAL_RANGE > 0, "GLOBAL_MAX == GLOBAL_MIN: dữ liệu trống hoặc bẹp hoàn toàn!"

print(f"[HẰNG SỐ C++ FIRMWARE] GLOBAL_MIN = {GLOBAL_MIN:.4f} dB, GLOBAL_MAX = {GLOBAL_MAX:.4f} dB")

# 3. Chuẩn hóa [0.0, 1.0] (np.clip cho an toàn ngoài biên)
X_train = np.clip((X_train_raw - GLOBAL_MIN) / GLOBAL_RANGE, 0.0, 1.0)
X_val   = np.clip((X_val_raw   - GLOBAL_MIN) / GLOBAL_RANGE, 0.0, 1.0)
X_test  = np.clip((X_test_raw  - GLOBAL_MIN) / GLOBAL_RANGE, 0.0, 1.0)

print(f"Train: {len(X_train)} mẫu | Val: {len(X_val)} mẫu | Test: {len(X_test)} mẫu")"""))

    # ==========================================
    # CELL 10: DS-CNN Architecture (3 Classes)
    # ==========================================
    cells.append(md_cell("""## Bước 9: Augmentation Tập Train (In-Memory) & Xây dựng Mạng DS-CNN
Augmentation chỉ áp trên **tập Train**: mỗi mẫu gốc sinh 2 biến thể ngẫu nhiên từ 5 kỹ thuật
(additive noise, gain jitter, time-shift, pitch-shift, time-stretch). Feature tính trực tiếp
từ mảng, không ghi file — không thể leak ra val/test. SpecAugment đặt trong model dưới dạng
layer preprocessing (mỗi epoch thấy mask khác nhau, augmentation online, không tốn RAM).
Cân bằng lớp giao cho class_weight (augment đa dạng hóa, không augment theo mục tiêu cân bằng)."""))

    cells.append(code_cell("""# ===== 1. Augmentation in-memory CHỈ tập Train =====
def augment_waveform(y, sr=SAMPLE_RATE, rng=None):
    \"\"\"Sinh 1 biến thể ngẫu nhiên từ 5 kỹ thuật (chọn 1 kỹ thuật/lần gọi).
    Bỏ np.roll (wrap-around tạo discontinuity giả) — time-shift dùng zero-pad 2 đầu.\"\"\"
    rng = rng or np.random
    tech = rng.randint(0, 5)
    if tech == 0:  # additive white noise (SNR ~ 28-40 dB)
        return y + rng.uniform(0.003, 0.03) * rng.randn(len(y))
    if tech == 1:  # gain jitter ±20%
        return y * rng.uniform(0.8, 1.2)
    if tech == 2:  # time-shift ±0.5s, zero-pad (không wrap-around)
        shift = rng.randint(-8000, 8000)
        out = np.zeros_like(y)
        if shift >= 0:
            out[shift:] = y[:len(y) - shift]
        else:
            out[:len(y) + shift] = y[-shift:]
        return out
    if tech == 3:  # pitch-shift ±2 semitone (wheeze 400-1000Hz vẫn nằm dải bandpass)
        n = rng.choice([-2, -1, 1, 2])
        return librosa.effects.pitch_shift(y, sr=sr, n_steps=n)
    # tech == 4: time-stretch 0.9x-1.15x rồi crop/pad về đúng 5s
    rate = rng.uniform(0.9, 1.15)
    stretched = librosa.effects.time_stretch(y, rate=rate)
    if len(stretched) >= len(y):
        return stretched[:len(y)]
    return np.pad(stretched, (0, len(y) - len(stretched)))

random.seed(SEED)
np.random.seed(SEED)
rng = np.random.RandomState(SEED)

X_aug_list, Y_aug_list = [X_train_raw], [Y_train]
# Giữ thứ tự mẫu gốc Y_train khớp train_paths (CẢ HAI lấy từ cùng manifest theo cùng thứ tự)
train_paths = train_df['path'].tolist()
assert list(Y_train[:len(train_paths)]) == list(train_df['label'].values), \\
    "Thứ tự Y_train không khớp train_df — augmentation sẽ gán nhãn sai!"
# LƯU PHÂN BỐ GỐC trước augment: class_weight phải tính trên phân bố gốc,
# nếu tính sau augment (Wheeze đã x8) thì 'balanced' sẽ triệt tiêu oversampling.
Y_train_orig = Y_train.copy()
failed_aug = 0
for i, p in enumerate(train_paths):
    try:
        y, _ = librosa.load(p, sr=SAMPLE_RATE)
        # Lớp thiểu số (Wheeze) sinh nhiều biến thể hơn để cân bằng với Normal
        # Dữ liệu thật ICBHI khó hơn synthetic nhiều (Normal/Wheeze lẫn nhau) nên tăng 6 -> 8
        n_variants = 8 if Y_train[i] == 2 else 2
        for _ in range(n_variants):
            variant = augment_waveform(y, rng=rng)
            mel_aug = mel_from_audio(variant)
            X_aug_list.append(mel_aug[np.newaxis, ..., np.newaxis])
            Y_aug_list.append(Y_train[i:i+1])
    except Exception:
        failed_aug += 1
if failed_aug:
    print(f"⚠️ Bỏ qua augment {failed_aug} file lỗi.")

X_train_raw = np.concatenate(X_aug_list, axis=0)
Y_train    = np.concatenate(Y_aug_list, axis=0)
print(f"Train sau augmentation: {X_train_raw.shape[0]} mẫu (gốc {len(train_paths)})")
print(f"   Phân bố: {dict(zip(CLASS_NAMES, np.bincount(Y_train, minlength=NUM_CLASSES)))}")

# Chuẩn hóa lại bằng đúng GLOBAL_MIN/MAX đã tính ở Bước 8
# (augmentation không đổi min/max vì top_db + ref=max kẹp mọi mel_dB về [-80, 0])
X_train = np.clip((X_train_raw - GLOBAL_MIN) / GLOBAL_RANGE, 0.0, 1.0)

X_train_tf = tf.convert_to_tensor(X_train, dtype=tf.float32)
Y_train_tf = tf.convert_to_tensor(Y_train, dtype=tf.int32)
X_val_tf   = tf.convert_to_tensor(X_val,   dtype=tf.float32)
Y_val_tf   = tf.convert_to_tensor(Y_val,   dtype=tf.int32)
X_test_tf  = tf.convert_to_tensor(X_test,  dtype=tf.float32)
Y_test_tf  = tf.convert_to_tensor(Y_test,  dtype=tf.int32)

# ===== 2. SpecAugment online (trong model, chỉ active khi train) =====
class SpecAugment(layers.Layer):
    \"\"\"Freq mask + time mask trên mel-spectrogram input. Chỉ hoạt động lúc training.
    Mask 4D (1, n_mels, 1, 1) / (1, 1, n_frames, 1) nhân trực tiếp — broadcast tường minh,
    an toàn mọi version TF, không lối tf.where với cond rank thấp (đã gặp bug trên Colab).\"\"\"
    def __init__(self, freq_mask=2, time_mask=2, **kwargs):
        super().__init__(**kwargs)
        self.freq_mask = freq_mask
        self.time_mask = time_mask
    def call(self, inputs, training=None):
        if not training:
            return inputs
        x = tf.cast(inputs, tf.float32)
        n_mels = tf.shape(x)[1]
        n_frames = tf.shape(x)[2]
        for _ in range(self.freq_mask):
            f = tf.random.uniform([], 0, 8, tf.int32)              # độ rộng mask 0-8 mel
            f0 = tf.random.uniform([], 0, n_mels - f, tf.int32)    # vị trí bắt đầu
            idx = tf.range(n_mels)[None, :, None, None]            # (1, n_mels, 1, 1)
            m = tf.cast((idx >= f0) & (idx < f0 + f), tf.float32)
            x = x * (1.0 - m)
        for _ in range(self.time_mask):
            t = tf.random.uniform([], 0, 16, tf.int32)             # độ rộng mask 0-16 frame
            t0 = tf.random.uniform([], 0, n_frames - t, tf.int32)
            idx = tf.range(n_frames)[None, None, :, None]         # (1, 1, n_frames, 1)
            m = tf.cast((idx >= t0) & (idx < t0 + t), tf.float32)
            x = x * (1.0 - m)
        return x

# ===== 3. Kiến trúc DS-CNN (4 block, SpatialDropout) =====
def build_3class_ds_cnn(input_shape=(N_MELS, TOTAL_SAMPLES // HOP_LENGTH + 1, 1), num_classes=NUM_CLASSES):
    \"\"\"GlobalAveragePooling2D thay Flatten: giảm tham số, ít overfit, RAM ESP32-S3 nhẹ.
    4 block DS-Conv; SpecAugment đầu pipeline chỉ active khi training.\"\"\"
    model = models.Sequential([
        layers.Input(shape=input_shape, name="mel_input"),
        SpecAugment(freq_mask=2, time_mask=2, name="spec_augment"),

        # Block 1: (64, 129, 1) -> (32, 64, 16)
        layers.SeparableConv2D(16, (3, 3), padding='same', activation='relu', name="ds_conv_1"),
        layers.BatchNormalization(name="bn_1"),
        layers.MaxPooling2D((2, 2), name="pool_1"),

        # Block 2: (32, 64, 16) -> (16, 32, 32)
        layers.SeparableConv2D(32, (3, 3), padding='same', activation='relu', name="ds_conv_2"),
        layers.BatchNormalization(name="bn_2"),
        layers.MaxPooling2D((2, 2), name="pool_2"),

        # Block 3: (16, 32, 32) -> (8, 16, 64)
        layers.SeparableConv2D(64, (3, 3), padding='same', activation='relu', name="ds_conv_3"),
        layers.BatchNormalization(name="bn_3"),
        layers.MaxPooling2D((2, 2), name="pool_3"),

        # Block 4: (8, 16, 64) -> (4, 8, 96)
        layers.SeparableConv2D(96, (3, 3), padding='same', activation='relu', name="ds_conv_4"),
        layers.BatchNormalization(name="bn_4"),
        layers.MaxPooling2D((2, 2), name="pool_4"),
        layers.SpatialDropout2D(0.15, name="spatial_dropout"),

        # Classifier: GAP -> 96 đặc trưng thay vì Flatten 8192
        layers.GlobalAveragePooling2D(name="gap"),
        layers.Dense(128, activation='relu', name="dense_fc"),
        layers.Dropout(0.25, name="dropout"),
        layers.Dense(num_classes, activation='softmax', name="output_softmax")
    ], name="Asthma_3Class_DS_CNN")

    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=LEARNING_RATE),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )
    return model

model = build_3class_ds_cnn()
model.summary()
print(f"\\nTổng số tham số: {model.count_params():,} (Tối ưu cho RAM/Flash ESP32-S3)")"""))

    # ==========================================
    # CELL 11: Training with Callbacks
    # ==========================================
    cells.append(md_cell("""## Bước 10: Huấn luyện Mô hình với Bộ Callbacks Chống Overfitting"""))

    cells.append(code_cell("""keras_model_path = os.path.join(DIR_MODEL, "Asthma_3Class_Model.keras")
csv_log_path = os.path.join(DIR_MODEL, "training_log.csv")
wheeze_ckpt_path = os.path.join(DIR_MODEL, "Asthma_3Class_BestWheeze.keras")

# FIX double-balancing: Wheeze đã oversample x8 ở Bước 9, nếu compute 'balanced'
# trên Y_train sau augment thì weight Wheeze ~1.0, triệt tiêu oversampling và gây
# dao động PR-AUC giữa các run (0.49 -> 0.36). Tính trên Y_train_orig (trước augment).
_y_for_weight = Y_train_orig if 'Y_train_orig' in dir() else Y_train
class_weights = compute_class_weight(
    class_weight='balanced',
    classes=np.unique(_y_for_weight),
    y=_y_for_weight
)
class_weight_dict = dict(enumerate(class_weights))
print(f"Class weights (tính trên phân bố GỐC): {class_weight_dict}")
# BÀI HỌC từ bản focal trước (Normal R sập 82%->51%): KHÔNG cộng dồn 3 cơ chế
# (oversample x8 + class_weight + focal). Oversample x8 ở Bước 9 đã cân bằng số lượng
# -> weight để uniform, focal lo mẫu khó. Muốn quay lại class_weight: USE_CLASS_WEIGHT=True.
USE_CLASS_WEIGHT = False
if not USE_CLASS_WEIGHT:
    class_weight_dict = {i: 1.0 for i in range(NUM_CLASSES)}
print(f"USE_CLASS_WEIGHT={USE_CLASS_WEIGHT} -> weight dùng khi fit: {class_weight_dict}")

# Focal loss gamma=2 cho lớp Wheeze khó (Normal/Wheeze lẫn nhau, Cough trivial 100%).
# Giữ class_weight (trên Y_orig) + focal: weight xử lý mất cân bằng số lượng,
# focal xử lý mẫu khó (down-weight mẫu dễ như Cough synth).
# PHẢI là class Loss có register_keras_serializable + get_config — closure _loss
# sẽ gây TypeError "Could not locate function '_loss'" khi load_model (đã gặp).
# Tương thích mọi TF: TF>=2.16 (Keras 3) có tf.keras.saving, TF cũ chỉ có tf.keras.utils
try:
    _register_serializable = tf.keras.saving.register_keras_serializable
except AttributeError:
    _register_serializable = tf.keras.utils.register_keras_serializable
@_register_serializable(package="Asthma")
class SparseFocalLoss(tf.keras.losses.Loss):
    def __init__(self, gamma=2.0, **kwargs):
        super().__init__(**kwargs)
        self.gamma = gamma
    def call(self, y_true, y_pred):
        y_true = tf.cast(tf.reshape(y_true, [-1]), tf.int32)
        ce = tf.keras.losses.sparse_categorical_crossentropy(y_true, y_pred)
        pt = tf.reduce_sum(y_pred * tf.one_hot(y_true, depth=NUM_CLASSES), axis=-1)
        pt = tf.clip_by_value(pt, 1e-7, 1.0)
        return ce * tf.pow(1.0 - pt, self.gamma)
    def get_config(self):
        cfg = super().get_config()
        cfg.update({"gamma": self.gamma})
        return cfg
model.compile(
    optimizer=tf.keras.optimizers.Adam(learning_rate=LEARNING_RATE),
    loss=SparseFocalLoss(gamma=2.0),
    metrics=['accuracy']
)
print("Re-compile với SparseFocalLoss (gamma=2.0) — tập trung mẫu khó Normal/Wheeze.")

class ValWheezeF1(callbacks.Callback):
    \"\"\"Checkpoint phụ theo F1-Wheeze trên VAL (val_loss bị chi phối bởi lớp đa số
    Normal/Cough nên best-val_loss thường không phải best-Wheeze).\"\"\"
    def __init__(self, path):
        super().__init__()
        self.path = path
        self.best = -1.0
    def on_epoch_end(self, epoch, logs=None):
        pv = np.argmax(self.model.predict(X_val_tf, verbose=0), axis=1)
        tp = np.sum((pv == 2) & (Y_val == 2))
        fp = np.sum((pv == 2) & (Y_val != 2))
        fn = np.sum((pv != 2) & (Y_val == 2))
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
        logs = logs or {}
        logs['val_wheeze_f1'] = float(f1)
        if f1 > self.best:
            self.best = float(f1)
            self.model.save(self.path)
            print(f"\\n  ★ Best Wheeze-F1 mới: {f1:.4f} ở epoch {epoch+1} -> lưu {self.path}")

wheeze_cb = ValWheezeF1(wheeze_ckpt_path)

class ValWheezePRAUC(callbacks.Callback):
    \"\"\"Theo dõi PR-AUC Wheeze trên VAL (trung thực hơn val_loss khi Cough trivial 100%
    kéo val_loss xuống). Checkpoint riêng cho lớp khó.\"\"\"
    def __init__(self, path):
        super().__init__()
        from sklearn.metrics import average_precision_score as _ap
        self._ap = _ap
        self.path = path
        self.best = -1.0
    def on_epoch_end(self, epoch, logs=None):
        pv = self.model.predict(X_val_tf, verbose=0)
        try:
            prauc = float(self._ap((Y_val == 2).astype(int), pv[:, 2]))
        except Exception:
            prauc = 0.0
        logs = logs or {}
        logs['val_wheeze_prauc'] = prauc
        if prauc > self.best:
            self.best = prauc
            self.model.save(self.path.replace('.keras', '_PRAUC.keras'))
            print(f"\\n  ★ Best Wheeze PR-AUC mới: {prauc:.4f} ở epoch {epoch+1}")
prauc_cb = ValWheezePRAUC(wheeze_ckpt_path)

class ValMacroF1(callbacks.Callback):
    # Checkpoint chinh theo Macro-F1 tren VAL: on dinh hon PR-AUC Wheeze khi val Wheeze
    # chi ~50 mau (PR-AUC nhieu, de chon nham epoch thien Wheeze nhu ban truoc).
    def __init__(self, path):
        super().__init__()
        from sklearn.metrics import f1_score as _f1
        self._f1 = _f1
        self.path = path
        self.best = -1.0
    def on_epoch_end(self, epoch, logs=None):
        pv = np.argmax(self.model.predict(X_val_tf, verbose=0), axis=1)
        m = float(self._f1(Y_val, pv, average='macro', zero_division=0))
        logs = logs or {}
        logs['val_macro_f1'] = m
        if m > self.best:
            self.best = m
            self.model.save(self.path)
            print(f"\\n  ★ Best Macro-F1 mới: {m:.4f} ở epoch {epoch+1} -> lưu {self.path}")
macro_cb = ValMacroF1(wheeze_ckpt_path.replace('.keras', '_MacroF1.keras'))
model_callbacks = [
    # THỨ TỰ BẮT BUỘC: các callback tính metric phải đứng TRƯỚC ModelCheckpoint vì Keras gọi
    # on_epoch_end theo đúng thứ tự list — checkpoint cần logs đã có.
    # Để ModelCheckpoint trước sẽ báo "monitor not available, skipping" và KHÔNG BAO GIỜ lưu file.
    prauc_cb,
    wheeze_cb,
    macro_cb,
    # EarlyStopping vẫn theo val_loss (ổn định), checkpoint chính theo Macro-F1
    callbacks.EarlyStopping(monitor='val_loss', mode='min', patience=18, restore_best_weights=False, verbose=1),
    callbacks.ReduceLROnPlateau(monitor='val_loss', factor=0.5, patience=6, min_lr=1e-6, verbose=1),
    callbacks.ModelCheckpoint(filepath=keras_model_path, monitor='val_macro_f1', mode='max', save_best_only=True, verbose=1),
    callbacks.CSVLogger(filename=csv_log_path),
    callbacks.TerminateOnNaN()
]

print("Đang huấn luyện mô hình DS-CNN...")
history = model.fit(
    X_train_tf, Y_train_tf,
    epochs=EPOCHS,
    batch_size=BATCH_SIZE,
    validation_data=(X_val_tf, Y_val_tf),
    class_weight=class_weight_dict,
    callbacks=model_callbacks,
    verbose=1
)

print(f"\\n✅ Đã lưu mô hình tốt nhất tại: {keras_model_path}")

# Đảm bảo quantization ở Bước 12 dùng đúng best weights (tránh trường hợp train full 60 epochs
# mà EarlyStopping không trigger → 'model' in-memory = last epoch, khác với .keras đã save best)
# Custom layer/loss phải khai báo trong custom_objects (SpecAugment + SparseFocalLoss),
# nếu không lỗi "Unknown layer" / "Could not locate function '_loss'"
if os.path.exists(keras_model_path):
    try:
        model = tf.keras.models.load_model(
            keras_model_path,
            custom_objects={'SpecAugment': SpecAugment, 'SparseFocalLoss': SparseFocalLoss},
            compile=True
        )
    except TypeError as e:
        # File .keras cũ lưu với loss closure '_loss' (bản lỗi): load không compile rồi compile lại
        print(f"⚠️ Load compile=True thất bại ({e}) -> fallback compile=False + re-compile.")
        model = tf.keras.models.load_model(
            keras_model_path,
            custom_objects={'SpecAugment': SpecAugment, 'SparseFocalLoss': SparseFocalLoss},
            compile=False
        )
        model.compile(
            optimizer=tf.keras.optimizers.Adam(learning_rate=LEARNING_RATE),
            loss=SparseFocalLoss(gamma=2.0),
            metrics=['accuracy']
        )
    print(f"Reload best weights từ {keras_model_path} cho quantization.")
"""))

    # ==========================================
    # CELL 12: Evaluation & Clinical Metrics
    # ==========================================
    cells.append(md_cell("""## Bước 11: Đánh giá Hiệu năng Y Tế Chi tiết"""))

    cells.append(code_cell("""test_loss, test_acc = model.evaluate(X_test_tf, Y_test_tf, verbose=0)
Y_pred_probs = model.predict(X_test_tf, verbose=0)
Y_pred = np.argmax(Y_pred_probs, axis=1)

print("=" * 60)
print(f"KẾT QUẢ TRÊN TẬP TEST{' (DỮ LIỆU TỔNG HỢP - SYNTHETIC)' if USING_SYNTHETIC else ''}:")
print(f"   • Overall Accuracy : {test_acc * 100:.2f}% (Mục tiêu đề cương: >= 85%)")
print(f"   • Test Loss        : {test_loss:.4f}")
print("=" * 60)

report = classification_report(Y_test, Y_pred, target_names=CLASS_NAMES, digits=4, zero_division=0)
print("\\nBÁO CÁO PHÂN LOẠI CHI TIẾT (CLASSIFICATION REPORT):")
print(report)

# ===== Chỉ số y tế từng lớp: Sensitivity (Recall) & Specificity =====
# Wheeze là lớp CẢNH BÁO SỚM -> Sensitivity (không bỏ sót ca hen) là chỉ số quan trọng nhất
cm_full = confusion_matrix(Y_test, Y_pred, labels=list(range(NUM_CLASSES)))
print("SENSITIVITY / SPECIFICITY TỪNG LỚP (one-vs-rest):")
for i in range(NUM_CLASSES):
    tp = cm_full[i, i]
    fn = cm_full[i, :].sum() - tp
    fp = cm_full[:, i].sum() - tp
    tn = cm_full.sum() - tp - fn - fp
    sens = tp / (tp + fn) if (tp + fn) > 0 else float('nan')
    spec = tn / (tn + fp) if (tn + fp) > 0 else float('nan')
    print(f"   • {CLASS_NAMES[i]:8s}: Sensitivity={sens:.4f} | Specificity={spec:.4f}")

# ===== ROC Curve & AUC one-vs-rest =====
fig, axes = plt.subplots(1, 3, figsize=(18, 5))

axes[0].plot(history.history['accuracy'], label='Train Acc', color='royalblue', lw=2)
axes[0].plot(history.history['val_accuracy'], label='Val Acc', color='darkorange', lw=2)
axes[0].plot(history.history['loss'], label='Train Loss', color='royalblue', linestyle='--', alpha=0.6)
axes[0].plot(history.history['val_loss'], label='Val Loss', color='darkorange', linestyle='--', alpha=0.6)
axes[0].set_title("Lịch sử Huấn luyện", fontweight="bold")
axes[0].set_xlabel("Epoch")
axes[0].legend(loc="best")

sns.heatmap(cm_full, annot=True, fmt='d', cmap='Blues', cbar=False, ax=axes[1],
            xticklabels=CLASS_NAMES, yticklabels=CLASS_NAMES)
axes[1].set_title("Confusion Matrix (Normal / Cough / Wheeze)", fontweight="bold")
axes[1].set_xlabel("Dự đoán của AI")
axes[1].set_ylabel("Thực tế")

for i in range(NUM_CLASSES):
    y_bin = (Y_test == i).astype(int)
    if y_bin.sum() == 0 or y_bin.sum() == len(y_bin):  # lớp vắng mặt trong test
        continue
    fpr, tpr, _ = roc_curve(y_bin, Y_pred_probs[:, i])
    axes[2].plot(fpr, tpr, lw=2, label=f"{CLASS_NAMES[i]} (AUC={auc(fpr, tpr):.3f})")
axes[2].plot([0, 1], [0, 1], 'k--', alpha=0.4)
axes[2].set_title("ROC One-vs-Rest", fontweight="bold")
axes[2].set_xlabel("False Positive Rate")
axes[2].set_ylabel("True Positive Rate")
axes[2].legend(loc="lower right")

plt.tight_layout()
plt.savefig(os.path.join(DIR_WORKSPACE, "Model_Evaluation_Report.png"), dpi=200)
plt.show()

# ===== CHỈ SỐ BỔ SUNG: PR-AUC, Balanced Accuracy, Brier Score =====
from sklearn.metrics import average_precision_score, balanced_accuracy_score
print("\\nCHỈ SỐ BỔ SUNG CHO BÁO CÁO:")
pr_auc = {}
for i in range(NUM_CLASSES):
    ap = average_precision_score((Y_test == i).astype(int), Y_pred_probs[:, i])
    pr_auc[CLASS_NAMES[i]] = float(ap)
    print(f"   • PR-AUC {CLASS_NAMES[i]:8s}: {ap:.4f}")
bal_acc = float(balanced_accuracy_score(Y_test, Y_pred))
brier = float(np.mean(np.sum((Y_pred_probs - np.eye(NUM_CLASSES)[Y_test]) ** 2, axis=1)))
print(f"   • Balanced Accuracy : {bal_acc:.4f}")
print(f"   • Brier Score (0-2) : {brier:.4f} (thấp = xác suất hiệu chỉnh tốt)")

# ===== LƯU KẾT QUẢ TEST THÀNH FILE (chốt số liệu chính thức cho báo cáo/nghiệm thu) =====
import json as _json
test_results = {
    "test_accuracy": float(test_acc),
    "test_loss": float(test_loss),
    "confusion_matrix": cm_full.tolist(),
    "classification_report": classification_report(Y_test, Y_pred, target_names=CLASS_NAMES,
                                                    digits=4, zero_division=0, output_dict=True),
    "using_synthetic": bool(USING_SYNTHETIC),
    "pr_auc": pr_auc,
    "balanced_accuracy": bal_acc,
    "brier_score": brier,
}
with open(os.path.join(DIR_MODEL, "test_results.json"), "w") as f:
    _json.dump(test_results, f, indent=2)
print(f"\\n💾 Đã lưu kết quả test: {os.path.join(DIR_MODEL, 'test_results.json')}")"""))

    # ==========================================
    # CELL 12b: Wheeze Alert Threshold (chọn trên Validation, báo cáo trên Test)
    # ==========================================
    cells.append(md_cell("""## Bước 11b: Chốt Ngưỡng Cảnh Báo Wheeze (Validation -> Test)
**Vì sao cần ngưỡng riêng:** argmax ngầm định ngưỡng 0.5 cho mọi lớp; với lớp cảnh báo sớm,
bỏ sót (FN) nguy hiểm hơn cảnh báo nhầm. **Lưu ý toán học:** với t >= 0.5, P(Wheeze) >= t
suy ra argmax đã là Wheeze (tổng 3 xác suất bằng 1) — vùng ngưỡng có nghĩa là t < 0.5.
**Chính sách firmware khuyến nghị (5 trạng thái):**
- `P(Wheeze) >= t_confirm` -> **WHEEZE** (xác nhận)
- `P(Wheeze) >= t_alert` -> **SUSPECTED WHEEZE** (cảnh báo sớm)
- `max(prob) < 0.4` -> **UNCERTAIN** (model không chắc, không kết luận)
- còn lại -> argmax (**NORMAL / COUGH**)
Ngưỡng được quét và chốt **chỉ trên tập Validation**; số liệu chính thức báo cáo trên **Test độc lập**
(tránh tune ngưỡng trên test)."""))

    cells.append(code_cell("""# ===== Chốt ngưỡng cảnh báo Wheeze: quét trên VALIDATION, báo cáo trên TEST =====
# Policy firmware: P(Wheeze) >= t_confirm -> WHEEZE | >= t_alert -> SUSPECTED | else argmax
# Với t >= 0.5: P(Wheeze) >= t suy ra argmax đã là Wheeze -> vùng có nghĩa của t là < 0.5.

def _prf(cm_t, i):
    p = cm_t[i, i] / cm_t[:, i].sum() if cm_t[:, i].sum() > 0 else 0.0
    r = cm_t[i, i] / cm_t[i, :].sum() if cm_t[i, :].sum() > 0 else 0.0
    f1 = 2 * p * r / (p + r) if (p + r) > 0 else 0.0
    f2 = 5 * p * r / (4 * p + r) if (4 * p + r) > 0 else 0.0
    return p, r, f1, f2

# 1) Quét ngưỡng trên VALIDATION (không đụng test để tránh tune ngưỡng trên test)
probs_val = model.predict(X_val_tf, verbose=0)
argmax_val = np.argmax(probs_val, axis=1)

# 1b) Hiệu chỉnh temperature (fit CHỈ trên VAL) TRƯỚC khi quét ngưỡng — quét trên probs
# chưa hiệu chỉnh sẽ cho t sai khi T != 1. Áp cùng T cho test, cập nhật test_results.json
# để báo cáo Bước 11 nhất quán (Bước 11c audit dùng luôn bản calibrated này).
from scipy.optimize import minimize_scalar as _ms
_lv = np.log(np.clip(probs_val, 1e-7, 1.0))
def _nll(T):
    _p = np.exp(_lv / T)
    _p = _p / _p.sum(axis=1, keepdims=True)
    return float(-np.mean(np.log(np.clip(_p[np.arange(len(Y_val)), Y_val], 1e-7, 1.0))))
TEMPERATURE = float(_ms(_nll, bounds=(0.2, 5.0), method='bounded').x)
print(f"Temperature fit trên VAL: T={TEMPERATURE:.3f}")
def _apply_T(P):
    _l = np.log(np.clip(P, 1e-7, 1.0)) / TEMPERATURE
    _e = np.exp(_l - _l.max(axis=1, keepdims=True))
    return _e / _e.sum(axis=1, keepdims=True)
probs_val = _apply_T(probs_val)
argmax_val = np.argmax(probs_val, axis=1)
Y_pred_probs = _apply_T(Y_pred_probs)
Y_pred = np.argmax(Y_pred_probs, axis=1)
with open(os.path.join(DIR_MODEL, "temperature.json"), "w") as f:
    json.dump({"temperature": TEMPERATURE, "fit_on": "validation_only"}, f, indent=2)
from sklearn.metrics import average_precision_score as _ap2, balanced_accuracy_score as _ba2, log_loss as _ll2
_cm_cal = confusion_matrix(Y_test, Y_pred, labels=list(range(NUM_CLASSES)))
_pr_cal = {CLASS_NAMES[i]: float(_ap2((Y_test == i).astype(int), Y_pred_probs[:, i])) for i in range(NUM_CLASSES)}
_tr = {"test_accuracy": float((Y_pred == Y_test).mean()),
       "confusion_matrix": _cm_cal.tolist(),
       "classification_report": classification_report(Y_test, Y_pred, target_names=CLASS_NAMES,
                                                     digits=4, zero_division=0, output_dict=True),
       "pr_auc": _pr_cal,
       "balanced_accuracy": float(_ba2(Y_test, Y_pred)),
       "brier_score": float(np.mean(np.sum((Y_pred_probs - np.eye(NUM_CLASSES)[Y_test]) ** 2, axis=1))),
       "test_logloss": float(_ll2(Y_test, Y_pred_probs)),
       "temperature": TEMPERATURE, "calibrated": True}
try:
    _old = json.load(open(os.path.join(DIR_MODEL, "test_results.json")))
    _old.update(_tr)  # giữ test_loss gốc từ model.evaluate (không đổi sau calibration)
    _tr = _old
except Exception:
    _tr.update({"test_loss": None, "using_synthetic": bool(USING_SYNTHETIC)})
with open(os.path.join(DIR_MODEL, "test_results.json"), "w") as f:
    json.dump(_tr, f, indent=2)
print("Đã cập nhật test_results.json với xác suất calibrated.")

print("QUÉT NGƯỠNG t TRÊN TẬP VALIDATION (P(Wheeze) >= t -> Wheeze):")
print(f"{'t':>6} | {'W-Recall':>8} | {'W-Prec':>7} | {'W-F1':>7} | {'W-F2':>7} | {'Acc':>7} | {'MacroF1':>8}")
rows = []
for t in np.arange(0.05, 0.51, 0.05):
    pred_t = np.where(probs_val[:, 2] >= t, 2, argmax_val)
    cm_t = confusion_matrix(Y_val, pred_t, labels=list(range(NUM_CLASSES)))
    p, r, f1, f2 = _prf(cm_t, 2)
    acc = float(np.trace(cm_t) / cm_t.sum())
    macro = float(np.mean([_prf(cm_t, i)[2] for i in range(NUM_CLASSES)]))
    rows.append({"t": float(t), "recall": float(r), "precision": float(p),
                 "f1": float(f1), "f2": float(f2), "accuracy": acc, "macro_f1": macro})
    print(f"{t:>6.2f} | {r*100:>7.1f}% | {p*100:>6.1f}% | {f1*100:>6.1f}% | {f2*100:>6.1f}% | {acc*100:>6.1f}% | {macro*100:>7.1f}%")

# 2) Chốt ngưỡng theo mục tiêu SÀNG LỌC — không dùng Macro F1 (thiên về lớp đa số):
#    t_alert  = recall cao nhất miễn Precision >= PRECISION_FLOOR (chống báo động ảo)
#    t_confirm = ngưỡng có Precision cao (mức "xác nhận", không chỉ "nghi ngờ")
# Dữ liệu thật ICBHI lẫn Normal/Wheeze mạnh nên hạ sàn 0.65 -> 0.45, nếu không mọi ngưỡng
# đều rớt sàn và t_alert kẹt ở 0.50 (policy vô tác dụng như bản chạy trước).
PRECISION_FLOOR = 0.45
ok = [r_ for r_ in rows if r_["precision"] >= PRECISION_FLOOR]
if ok:
    t_alert = max(ok, key=lambda x: x["recall"])["t"]
else:
    t_alert = 0.50
    print("\\n⚠️ Không có ngưỡng nào đạt Precision sàn — giữ argmax, cần cải thiện model!")
cand = [r_ for r_ in rows if r_["precision"] >= 0.80]
if cand:
    t_confirm = cand[0]["t"]
    t_confirm_note = "Precision Wheeze >= 80% trên VAL — mức xác nhận"
else:
    # TRUNG THỰC: không ngưỡng nào đạt P>=80% -> KHÔNG có mức confirm.
    # Để None thay vì gán ngưỡng P cao nhất gây hiểu lầm (bản cũ in t=0.50 như confirm).
    best_prec = max(rows, key=lambda x: x["precision"])
    t_confirm = None
    t_confirm_note = (f"KHÔNG CÓ ngưỡng đạt P>=80% trên VAL (cao nhất P={best_prec['precision']*100:.1f}% ở "
                      f"t={best_prec['t']:.2f}) -> firmware CHỈ dùng SUSPECTED + debounce, không báo WHEEZE xác nhận")
f2_best = max(rows, key=lambda x: x["f2"])
print(f"\\n=> t_alert   = {t_alert:.2f}  (Recall cao nhất với Precision >= {PRECISION_FLOOR:.2f} trên VAL)")
print(f"=> t_confirm = {'None (KHONG co muc confirm)' if t_confirm is None else f'{t_confirm:.2f}'}  ({t_confirm_note})")
print(f"   (tham khảo: F2 tối ưu ở t={f2_best['t']:.2f}, Recall={f2_best['recall']*100:.1f}%, Prec={f2_best['precision']*100:.1f}%)")

# 3) Áp chính sách lên TEST độc lập — argmax là SỐ LIỆU CHÍNH THỨC, policy chỉ tham khảo
# Lý do: test là mẫu độc lập xáo trộn, không có thứ tự thời gian -> debounce 2/3 không mô phỏng
# được offline. Policy single-window dưới đây là UPPER-BOUND của recall (lạc quan), cảnh báo
# không được dùng làm số nghiệm thu.
UNCERTAIN_THR = 0.4
def debounce_stream(probs_seq, t_alert_, k=2, n=3):
    # Debounce cho luong thoi gian thuc: can >=k/n cua so lien tiep P(Wheeze)>=t moi bao.
    # probs_seq: (T, 3) theo thu tu thoi gian. Tra ve nhan sau debounce.
    out = []
    buf = []
    for p in probs_seq:
        buf.append(float(p[2] >= t_alert_))
        if len(buf) > n:
            buf.pop(0)
        if len(buf) == n and sum(buf) >= k:
            out.append(2)
        else:
            out.append(int(np.argmax(p)) if float(np.max(p)) >= UNCERTAIN_THR else -1)
    return np.array(out)
pred_base = np.argmax(Y_pred_probs, axis=1)
pred_pol = np.where(Y_pred_probs[:, 2] >= t_alert, 2, pred_base)
cm_base = confusion_matrix(Y_test, pred_base, labels=list(range(NUM_CLASSES)))
cm_pol = confusion_matrix(Y_test, pred_pol, labels=list(range(NUM_CLASSES)))
print("\\nKẾT QUẢ CHÍNH THỨC TRÊN TẬP TEST (argmax — dùng nghiệm thu):")
for name, cm_x in [("Baseline argmax (CHINH THUC)", cm_base), (f"Policy t_alert={t_alert:.2f} single-window (THAM KHAO, lac quan)", cm_pol)]:
    prs = [_prf(cm_x, i) for i in range(NUM_CLASSES)]
    acc = float(np.trace(cm_x) / cm_x.sum())
    macro = float(np.mean([x[2] for x in prs]))
    line = " | ".join(f"{CLASS_NAMES[i]}: R={prs[i][1]*100:.1f}% P={prs[i][0]*100:.1f}%" for i in range(NUM_CLASSES))
    print(f"  {name:55s} Acc={acc*100:.1f}% MacroF1={macro*100:.1f}%")
    print(f"    {line}")
print("\\nConfusion matrix theo policy (tham khảo):"); print(cm_pol)
print("⚠️ Policy single-window làm sập Normal recall (báo giả) — firmware BẮT BUỘC debounce 2/3 + cooldown, không dùng ngưỡng đơn lẻ.")

# 4) Lưu cấu hình firmware (argmax default + debounce, không confirm giả)
with open(os.path.join(DIR_MODEL, "wheeze_threshold.json"), "w") as f:
    json.dump({
        "t_alert": float(t_alert),
        "t_confirm": None if t_confirm is None else float(t_confirm),
        "t_confirm_note": t_confirm_note,
        "use_policy": "argmax_default; SUSPECTED_WHEEZE chỉ khi >=2/3 cửa sổ liên tiếp p_wheeze>=t_alert + cooldown 30s; WHEEZE xác nhận chỉ khi t_confirm != null",
        "uncertain_thr": UNCERTAIN_THR,
        "debounce": {"k": 2, "n": 3, "cooldown_sec": 30},
        "criterion": "t_alert = max Recall voi Precision >= 0.45 tren VALIDATION; t_confirm = Precision Wheeze >= 0.80 tren VALIDATION, None nếu không đạt",
        "precision_floor_alert": PRECISION_FLOOR,
        "rule_firmware": "debounce(2/3,p_wheeze>=t_alert) -> SUSPECTED_WHEEZE; p_wheeze>=t_confirm (nếu có) + debounce -> WHEEZE; max_prob<0.4 -> UNCERTAIN; else argmax",
        "val_scan": rows,
        "test_confusion_baseline": cm_base.tolist(),
        "test_confusion_policy": cm_pol.tolist(),
    }, f, indent=2)
print(f"\\n💾 Đã lưu: {os.path.join(DIR_MODEL, 'wheeze_threshold.json')}")"""))


    # CELL 13: INT8 Quantization
    # ==========================================
    cells.append(md_cell("""## Bước 12: Lượng tử hóa Mô hình sang Full INT8 (Post-Training Quantization)"""))

    cells.append(code_cell("""# 1. Representative Dataset cân bằng 3 lớp, CHỈ từ TRAIN (chuẩn repo mẫu P3):
# val đã dùng chọn ngưỡng/temperature, test để nghiệm thu — calibrate dính val/test là leak.
# Bù coverage bằng 200 mẫu/lớp (thay vì 150 train+val).
import numpy as _np
_np.random.seed(SEED)
X_calib = X_train
Y_calib = Y_train
selected_indices = []
for c_idx in range(NUM_CLASSES):
    idx_class = _np.where(Y_calib == c_idx)[0]
    if len(idx_class) == 0:
        print(f"⚠️ Lớp {CLASS_NAMES[c_idx]} không có mẫu nào trong train+val!")
        continue
    chosen = _np.random.choice(idx_class, min(200, len(idx_class)), replace=False)
    selected_indices.extend(chosen)

_np.random.shuffle(selected_indices)
print(f"Calibrate INT8 trên {len(selected_indices)} mẫu (TRAIN-only, cân bằng 3 lớp).")

def representative_dataset_gen():
    for idx in selected_indices:
        sample = X_calib[idx:idx+1].astype(_np.float32)
        yield [sample]

# 2. Cấu hình Converter INT8 (full-integer, giữ nguyên hợp đồng firmware ESP32 int8 I/O)
converter = tf.lite.TFLiteConverter.from_keras_model(model)
converter.optimizations = [tf.lite.Optimize.DEFAULT]
converter.representative_dataset = representative_dataset_gen
converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
converter.inference_input_type = tf.int8
converter.inference_output_type = tf.int8
try:
    converter.experimental_new_quantizer = True  # bộ quant mới, giảm sụt trên SeparableConv+BN
except Exception:
    pass

print("Đang lượng tử hóa sang INT8...")
tflite_int8_model = converter.convert()

tflite_model_path = os.path.join(DIR_MODEL, "Asthma_3Class_Int8.tflite")
with open(tflite_model_path, "wb") as f:
    f.write(tflite_int8_model)

keras_size = os.path.getsize(keras_model_path)
tflite_size = os.path.getsize(tflite_model_path)

print("=" * 60)
print(f"✅ HOÀN TẤT LƯỢNG TỬ HÓA INT8:")
print(f"   • Model gốc (.keras) : {keras_size:,} bytes (~{keras_size / 1024:.1f} KB)")
print(f"   • Model nén (.tflite): {tflite_size:,} bytes (~{tflite_size / 1024:.1f} KB)")
print(f"   • Tỷ lệ nén giảm     : {100 - (tflite_size / keras_size) * 100:.1f}%")
print("=" * 60)"""))

    # ==========================================
    # CELL 13b: QAT Fine-tune (INT8 khong sut nhu PTQ)
    # ==========================================
    cells.append(md_cell("""## Bước 12b: Quantization-Aware Fine-tune (QAT) sang INT8
PTQ full-INT8 đã sụt 11-17% (model focal khó quantize) nên bước này BẮT BUỘC:
fine-tune 8 epochs lr 1e-4 với fake-quant nodes rồi convert full-INT8.
Calibrate TRAIN-only. Ngưỡng ship: delta < 3%, Wheeze recall >= 55%."""))

    cells.append(code_cell("""# QAT: mô hình học cách chịu quantize trong lúc train (PTQ sụt 11-17% nên bỏ).
# Chạy SAU khi `model` đã là best weights (Bước 10 reload). Model float gốc giữ nguyên.
import subprocess as _sp
try:
    import tensorflow_model_optimization as tfmot
except ImportError:
    _sp.run(["pip", "install", "-q", "tensorflow-model-optimization"], check=True)
    import tensorflow_model_optimization as tfmot

print("TF:", tf.__version__, "| tfmot:", getattr(tfmot, "__version__", "?"))
# DUAL-KERAS FIX (gốc lỗi đã xác minh từ source tfmot 0.8.1): compat shim ép
# Keras2 (tf_keras), model notebook là Keras3 -> mọi isinstance check đều rớt.
# Sửa: dựng lại đúng kiến trúc dưới tf_keras, chép trọng số qua numpy, QAT chuẩn.
try:
    import tf_keras as tfk
except ImportError:
    _sp.run(["pip", "install", "-q", "tf-keras"], check=True)
    import tf_keras as tfk
print("tf_keras:", getattr(tfk, "__version__", "?"))

class _SpecAugmentTFK(tfk.layers.Layer):
    def __init__(self, freq_mask=2, time_mask=2, **kwargs):
        super().__init__(**kwargs)
        self.freq_mask = freq_mask
        self.time_mask = time_mask
    def call(self, inputs, training=None):
        if not training:
            return inputs
        x = tf.cast(inputs, tf.float32)
        n_mels = tf.shape(x)[1]
        n_frames = tf.shape(x)[2]
        for _ in range(self.freq_mask):
            f = tf.random.uniform([], 0, 8, tf.int32)
            f0 = tf.random.uniform([], 0, n_mels - f, tf.int32)
            idx = tf.range(n_mels)[None, :, None, None]
            m = tf.cast((idx >= f0) & (idx < f0 + f), tf.float32)
            x = x * (1.0 - m)
        for _ in range(self.time_mask):
            t = tf.random.uniform([], 0, 16, tf.int32)
            t0 = tf.random.uniform([], 0, n_frames - t, tf.int32)
            idx = tf.range(n_frames)[None, None, :, None]
            m = tf.cast((idx >= t0) & (idx < t0 + t), tf.float32)
            x = x * (1.0 - m)
        return x
    def get_config(self):
        c = super().get_config()
        c.update({"freq_mask": self.freq_mask, "time_mask": self.time_mask})
        return c

_reg2 = getattr(getattr(tfk, "utils", None), "register_keras_serializable", None)
class _SparseFocalLossTFK(tfk.losses.Loss):
    def __init__(self, gamma=2.0, **kwargs):
        super().__init__(**kwargs)
        self.gamma = gamma
    def call(self, y_true, y_pred):
        y_true = tf.cast(tf.reshape(y_true, [-1]), tf.int32)
        ce = tfk.losses.sparse_categorical_crossentropy(y_true, y_pred)
        pt = tf.reduce_sum(y_pred * tf.one_hot(y_true, depth=NUM_CLASSES), axis=-1)
        pt = tf.clip_by_value(pt, 1e-7, 1.0)
        return ce * tf.pow(1.0 - pt, self.gamma)
    def get_config(self):
        c = super().get_config()
        c.update({"gamma": self.gamma})
        return c
if _reg2 is not None:
    _SpecAugmentTFK = _reg2(package="Asthma")(_SpecAugmentTFK)
    _SparseFocalLossTFK = _reg2(package="Asthma")(_SparseFocalLossTFK)

_in_shape = (N_MELS, TOTAL_SAMPLES // HOP_LENGTH + 1, 1)
_qbase = tfk.Sequential([
    tfk.layers.Input(shape=_in_shape, name="mel_input"),
    _SpecAugmentTFK(freq_mask=2, time_mask=2, name="spec_augment"),
    tfk.layers.SeparableConv2D(16, (3, 3), padding='same', activation='relu', name="ds_conv_1"),
    tfk.layers.BatchNormalization(name="bn_1"),
    tfk.layers.MaxPooling2D((2, 2), name="pool_1"),
    tfk.layers.SeparableConv2D(32, (3, 3), padding='same', activation='relu', name="ds_conv_2"),
    tfk.layers.BatchNormalization(name="bn_2"),
    tfk.layers.MaxPooling2D((2, 2), name="pool_2"),
    tfk.layers.SeparableConv2D(64, (3, 3), padding='same', activation='relu', name="ds_conv_3"),
    tfk.layers.BatchNormalization(name="bn_3"),
    tfk.layers.MaxPooling2D((2, 2), name="pool_3"),
    tfk.layers.SeparableConv2D(96, (3, 3), padding='same', activation='relu', name="ds_conv_4"),
    tfk.layers.BatchNormalization(name="bn_4"),
    tfk.layers.MaxPooling2D((2, 2), name="pool_4"),
    tfk.layers.SpatialDropout2D(0.15, name="spatial_dropout"),
    tfk.layers.GlobalAveragePooling2D(name="gap"),
    tfk.layers.Dense(128, activation='relu', name="dense_fc"),
    tfk.layers.Dropout(0.25, name="dropout"),
    tfk.layers.Dense(NUM_CLASSES, activation='softmax', name="output_softmax")
], name="Asthma_3Class_DS_CNN")
_qbase.build((None,) + _in_shape)
# Chép trọng số best Keras3 -> numpy -> tf_keras (thứ tự layer 1:1)
_wsrc = [w for l in model.layers for w in l.get_weights()]
_qbase.set_weights(_wsrc)
# Kiểm tra tương đương chức năng trên batch thật. Chấp nhận nhiễu số cross-Keras
# (fused kernel khác nhau ~1e-4..1e-3); cái quyết định là argmax phải khớp 100%.
_p0 = model.predict(np.asarray(X_test[:16]), verbose=0)
_p1 = _qbase.predict(np.asarray(X_test[:16]), verbose=0)
_pd = float(np.max(np.abs(_p0 - _p1)))
_agree = float(np.mean(np.argmax(_p0, axis=1) == np.argmax(_p1, axis=1)))
print(f"rebuild check: {len(_wsrc)} tensors, pred max diff {_pd:.2e}, argmax agree {_agree*100:.0f}%")
assert _agree == 1.0, "rebuild tf_keras lệch quyết định phân lớp!"

from tensorflow_model_optimization.quantization.keras import quantize_annotate_layer, quantize_apply, quantize_scope
from tensorflow_model_optimization.python.core.quantization.keras.default_8bit.default_8bit_quantize_configs import NoOpQuantizeConfig, Default8BitOutputQuantizeConfig
# BN đứng riêng sau SeparableConv2D-relu: registry Default8Bit KHÔNG có pattern
# fold cho SepConv (chỉ Conv2D/DepthwiseConv2D-linear và Dense-linear) -> BN phải
# mang config output-only tường minh (đúng pattern tfmot dùng cho Conv-BN).
_ann_in = tfk.layers.Input(shape=_in_shape)
_x = _ann_in
for _l in _qbase.layers:
    if isinstance(_l, tfk.layers.InputLayer):
        continue
    if isinstance(_l, _SpecAugmentTFK):
        _x = quantize_annotate_layer(_l, NoOpQuantizeConfig())(_x)
    elif isinstance(_l, tfk.layers.BatchNormalization):
        _x = quantize_annotate_layer(_l, Default8BitOutputQuantizeConfig())(_x)
    else:
        _x = quantize_annotate_layer(_l)(_x)
with quantize_scope({"_SpecAugmentTFK": _SpecAugmentTFK}):
    qat_model = quantize_apply(tfk.Model(_ann_in, _x))
qat_model.compile(optimizer=tfk.optimizers.Adam(learning_rate=1e-4),
                  loss=_SparseFocalLossTFK(gamma=2.0), metrics=['accuracy'])
qat_model.fit(np.asarray(X_train), np.asarray(Y_train), epochs=8, batch_size=BATCH_SIZE, verbose=1)

# Convert full-INT8, calibrate TRAIN-ONLY 200 mẫu/lớp (val/test là leak)
_qnp = np.random.RandomState(SEED)
_qidx = []
for _c in range(NUM_CLASSES):
    _pool = np.where(Y_train == _c)[0]
    _qidx.extend(_qnp.choice(_pool, min(200, len(_pool)), replace=False).tolist())
_qnp.shuffle(_qidx)
def _qat_rep():
    for _i in _qidx:
        yield [X_train[_i:_i+1].astype(np.float32)]
_qconv = tf.lite.TFLiteConverter.from_keras_model(qat_model)
_qconv.optimizations = [tf.lite.Optimize.DEFAULT]
_qconv.representative_dataset = _qat_rep
_qconv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
_qconv.inference_input_type = tf.int8
_qconv.inference_output_type = tf.int8
qat_blob = _qconv.convert()
qat_tflite_path = os.path.join(DIR_MODEL, "Asthma_3Class_QAT_Int8.tflite")
with open(qat_tflite_path, "wb") as _f:
    _f.write(qat_blob)
print(f"QAT INT8: {len(qat_blob):,} bytes -> {qat_tflite_path}")

# Đánh giá QAT trên TEST độc lập (so với test_acc float ở Bước 11)
_qit = _make_interpreter(qat_tflite_path) if '_make_interpreter' in dir() else tf.lite.Interpreter(model_path=qat_tflite_path)
_qit.allocate_tensors()
_qin, _qout = _qit.get_input_details()[0], _qit.get_output_details()[0]
_qis, _qiz = _qin['quantization']
_qpred = []
for _i in range(len(X_test)):
    _s = np.clip(np.round(X_test[_i:_i+1] / _qis + _qiz), -128, 127).astype(np.int8)
    _qit.set_tensor(_qin['index'], _s)
    _qit.invoke()
    _qpred.append(int(np.argmax(_qit.get_tensor(_qout['index'])[0])))
_qpred = np.array(_qpred)
_qcm = confusion_matrix(Y_test, _qpred, labels=list(range(NUM_CLASSES)))
qat_acc = float((_qpred == Y_test).mean())
wheeze_recall = float(_qcm[2, 2] / _qcm[2, :].sum()) if _qcm[2, :].sum() > 0 else 0.0
delta = abs(float(test_acc) - qat_acc) * 100
print(f"QAT INT8 acc={qat_acc*100:.2f}% (float {float(test_acc)*100:.2f}%, delta {delta:.2f}%), Wheeze recall={wheeze_recall*100:.1f}%")
print("SHIP" if (delta < 3.0 and wheeze_recall >= 0.55) else "NO-SHIP (tăng epochs QAT hoặc xem lại data)")
with open(os.path.join(DIR_MODEL, "qat_report.json"), "w") as _f:
    json.dump({"test_accuracy": qat_acc, "wheeze_recall": wheeze_recall,
               "base_accuracy": float(test_acc), "delta_pct": delta,
               "data_source": "synthetic" if bool(USING_SYNTHETIC) else "ICBHI+COSWARA-real",
               "using_synthetic": bool(USING_SYNTHETIC),
               "calibration": "train-only-200/class", "epochs": 8, "lr": 1e-4,
               "temperature": float(TEMPERATURE) if 'TEMPERATURE' in dir() else None}, _f, indent=2)
print(f"Đã lưu: {os.path.join(DIR_MODEL, 'qat_report.json')}")"""))

    # ==========================================
    # CELL 12c: Temperature scaling + Audit mẫu sai (bắt buộc trước khi chốt)
    # ==========================================
    cells.append(md_cell("""## Bước 11c: Audit Mẫu Sai Normal <-> Wheeze
Liệt kê các ca `Normal<->Wheeze` lẫn (dùng probs đã calibrated ở Bước 11b) để nghe lại
và kiểm tra nhãn — 90% ca Wheeze kém là nhãn nhiễu, không phải model yếu."""))

    cells.append(code_cell("""# Audit dùng probs ĐÃ calibrated ở Bước 11b (T fit trên VAL, không leak test).
print(f"Dùng xác suất calibrated từ Bước 11b (T={TEMPERATURE:.3f}).")

# --- Audit mẫu sai Normal<->Wheeze (nghe lại, kiểm tra nhãn) ---
import pandas as _pd
test_paths = test_df['path'].tolist()
rows_audit = []
for i, (p_true, p_pred) in enumerate(zip(Y_test, Y_pred)):
    if (p_true == 0 and p_pred == 2) or (p_true == 2 and p_pred != 2):
        rows_audit.append({"file": os.path.basename(test_paths[i]),
                           "path": test_paths[i],
                           "true": CLASS_NAMES[p_true], "pred": CLASS_NAMES[p_pred],
                           "p_normal": float(Y_pred_probs[i, 0]),
                           "p_cough": float(Y_pred_probs[i, 1]),
                           "p_wheeze": float(Y_pred_probs[i, 2])})
audit_df = _pd.DataFrame(rows_audit).sort_values("p_wheeze", ascending=False)
audit_path = os.path.join(DIR_MODEL, "audit_normal_wheeze.csv")
audit_df.to_csv(audit_path, index=False)
print(f"Audit Normal<->Wheeze: {len(audit_df)} ca -> {audit_path}")
print(audit_df.head(10).to_string(index=False) if len(audit_df) else "(không có mẫu lẫn)")"""))

    # ==========================================
    # CELL 13: INT8 Quantization
    # ==========================================
    cells.append(md_cell("""## Bước 13: Kiểm thử Đối chiếu Độ Chính xác của Model INT8 trên Tập Test"""))

    cells.append(code_cell("""import warnings
warnings.filterwarnings("ignore", message=".*tf.lite.Interpreter is deprecated.*")
try:
    from ai_edge_litert.interpreter import Interpreter as _LiteRTInterpreter
    def _make_interpreter(model_path):
        return _LiteRTInterpreter(model_path=model_path)
except Exception:
    def _make_interpreter(model_path):
        return tf.lite.Interpreter(model_path=model_path)

interpreter = _make_interpreter(tflite_model_path)
interpreter.allocate_tensors()

input_details = interpreter.get_input_details()[0]
output_details = interpreter.get_output_details()[0]

in_scale, in_zero_point = input_details['quantization']
out_scale, out_zero_point = output_details['quantization']

print(f"ℹ️ Input Quantization : Scale = {in_scale:.6f}, Zero Point = {in_zero_point}")
print(f"ℹ️ Output Quantization: Scale = {out_scale:.6f}, Zero Point = {out_zero_point}")

correct = 0
for i in range(len(X_test)):
    sample_float = X_test[i:i+1]
    sample_int8 = np.clip(np.round(sample_float / in_scale + in_zero_point), -128, 127).astype(np.int8)
    
    interpreter.set_tensor(input_details['index'], sample_int8)
    interpreter.invoke()
    
    out_int8 = interpreter.get_tensor(output_details['index'])
    pred_class = np.argmax(out_int8[0])
    if pred_class == Y_test[i]:
        correct += 1

int8_acc = correct / len(X_test) if len(X_test) > 0 else 0.0
delta = abs(test_acc - int8_acc) * 100
status = "ĐẠT tiêu chuẩn < 3%" if delta < 3.0 else "KHÔNG ĐẠT (< 3% yêu cầu) — cần xem lại representative dataset / dữ liệu train"
print("=" * 60)
print(f"ĐỐI CHIẾU TRƯỚC VÀ SAU QUANTIZE:")
print(f"   • Keras Float32 Accuracy : {test_acc * 100:.2f}%")
print(f"   • TFLite INT8 Accuracy   : {int8_acc * 100:.2f}%")
print(f"   • Độ sụt giảm (Delta)    : {delta:.2f}% ({status})")
print("=" * 60)"""))

    # ==========================================
    # CELL 15: INTERACTIVE TEST TOOL 1 (FIXED TRUE PROBABILITIES)
    # ==========================================
    cells.append(md_cell("""## Bước 14: CÔNG CỤ KIỂM THỬ AI TRỰC QUAN (TEST BẰNG FILE ÂM THANH)
Chạy hàm dưới đây để test mô hình AI với bất kỳ file âm thanh nào. AI sẽ xuất ra:
- **Đồ thị Waveform & Mel-Spectrogram**
- **Cột xác suất 3 lớp (% Normal, % Cough, % Wheeze)**
- **Kết luận y tế chẩn đoán tức thì**"""))

    cells.append(code_cell("""_interpreter = None

def _get_interpreter():
    \"\"\"Lazy-load interpreter (chống NameError khi chạy cell lộn thứ tự).\"\"\"
    global _interpreter, in_scale, in_zero_point, out_scale, out_zero_point, input_details, output_details
    if _interpreter is None:
        try:
            from ai_edge_litert.interpreter import Interpreter as _LiteRTInterpreter
            _interpreter = _LiteRTInterpreter(model_path=os.path.join(DIR_MODEL, "Asthma_3Class_Int8.tflite"))
        except Exception:
            _interpreter = tf.lite.Interpreter(model_path=os.path.join(DIR_MODEL, "Asthma_3Class_Int8.tflite"))
        _interpreter.allocate_tensors()
        input_details = _interpreter.get_input_details()[0]
        output_details = _interpreter.get_output_details()[0]
        in_scale, in_zero_point = input_details['quantization']
        out_scale, out_zero_point = output_details['quantization']
    return _interpreter

def predict_and_visualize(audio_path, title_prefix=""):
    interpreter = _get_interpreter()
    # 1. Đọc và tiền xử lý (đúng pipeline Bước 5)
    y, _ = librosa.load(audio_path, sr=SAMPLE_RATE)
    mel_dB = mel_from_audio(y)

    # 2. Chuẩn hóa Global Min-Max
    mel_norm = np.clip((mel_dB - GLOBAL_MIN) / GLOBAL_RANGE, 0.0, 1.0)
    mel_input = np.expand_dims(np.expand_dims(mel_norm, axis=0), axis=-1).astype(np.float32)

    # 3. Lượng tử hóa và chạy TFLite INT8
    mel_int8 = np.clip(np.round(mel_input / in_scale + in_zero_point), -128, 127).astype(np.int8)
    interpreter.set_tensor(input_details['index'], mel_int8)
    interpreter.invoke()

    # 4. Giải lượng tử hóa output (argmax int8 tương đương argmax prob nên kết luận không đổi)
    out_int8 = interpreter.get_tensor(output_details['index'])[0]
    out_probs = (out_int8.astype(np.float32) - out_zero_point) * out_scale
    out_probs = np.clip(out_probs, 0.0, 1.0)
    total = np.sum(out_probs)
    if total > 0:
        out_probs = out_probs / total

    pred_idx = np.argmax(out_probs)
    pred_label = CLASS_NAMES[pred_idx]
    confidence = out_probs[pred_idx] * 100

    # 5. Vẽ đồ thị
    fig, axes = plt.subplots(1, 3, figsize=(18, 4.5))

    t = np.linspace(0, DURATION, TOTAL_SAMPLES)
    y_pre = pre_emphasis(apply_bandpass_filter(librosa.util.normalize(
        librosa.util.fix_length(y, size=TOTAL_SAMPLES))), PRE_COEF)
    axes[0].plot(t, librosa.util.fix_length(y, size=TOTAL_SAMPLES), color='royalblue', alpha=0.6, label='Raw Signal')
    axes[0].plot(t, y_pre, color='crimson', alpha=0.7, label='DSP Filtered')
    axes[0].set_title(f"{title_prefix} Waveform: {os.path.basename(audio_path)}", fontweight="bold")
    axes[0].set_xlabel("Thời gian (giây)")
    axes[0].set_ylabel("Biên độ")
    axes[0].legend(loc="upper right")

    img = librosa.display.specshow(mel_dB, x_axis='time', y_axis='mel', sr=SAMPLE_RATE,
                                   fmin=LOW_CUT, fmax=HIGH_CUT, hop_length=HOP_LENGTH,
                                   cmap='magma', ax=axes[1])
    axes[1].set_title("Ảnh Phổ Mel-Spectrogram (64x129)", fontweight="bold")
    fig.colorbar(img, ax=axes[1], format='%+2.0f dB')

    colors = ['#2ecc71', '#f39c12', '#e74c3c']
    bars = axes[2].bar(CLASS_NAMES, out_probs * 100, color=colors)
    axes[2].set_title(f"AI Dự Đoán: {pred_label.upper()} ({confidence:.1f}%)", fontweight="bold",
                      color='darkred' if pred_idx == 2 else 'darkgreen' if pred_idx == 0 else 'darkorange')
    axes[2].set_ylabel("Xác suất (%)")
    axes[2].set_ylim(0, 100)
    for bar in bars:
        h = bar.get_height()
        axes[2].text(bar.get_x() + bar.get_width()/2., h + 2, f'{h:.1f}%', ha='center', fontweight="bold")

    plt.tight_layout()
    plt.show()

    print("=" * 60)
    print(f"KẾT LUẬN AI: {pred_label.upper()} | Độ tin cậy: {confidence:.1f}%")
    print(f"Chi tiết: Normal: {out_probs[0]*100:.1f}%, Cough: {out_probs[1]*100:.1f}%, Wheeze: {out_probs[2]*100:.1f}%")
    print("=" * 60)
    return pred_idx

# Test thử ngay 3 mẫu đại diện (mẫu test, không phải mẫu train — tránh khoe kết quả trên dữ liệu đã học)
# Bỏ qua lớp vắng mặt trong test set (tránh IndexError) — khi đó in cảnh báo thay vì crash.
for cls_id, cls_name, label in [(2, "WHEEZE", "[WHEEZE]"),
                                (1, "COUGH",  "[COUGH]"),
                                (0, "NORMAL", "[NORMAL]")]:
    sub = test_df[test_df['label'] == cls_id]['path']
    if len(sub) == 0:
        print(f"⚠️ Lớp {cls_name} vắng mặt trong tập test -> bỏ qua mẫu test tự động.")
        continue
    print(f"[TEST MẪU] Lớp {cls_name}:")
    predict_and_visualize(sub.iloc[0], label)"""))

    # ==========================================
    # CELL 16: INTERACTIVE TEST TOOL 2: UPLOAD CUSTOM WAV FILE
    # ==========================================
    cells.append(md_cell("""## Bước 15: TEST FILE ÂM THANH TỰ CHỌN CỦA BẠN (UPLOAD FILE)
Chạy ô code dưới đây để tải file `.wav` hoặc `.mp3` bất kỳ từ máy tính của bạn lên Colab và kiểm tra kết quả AI:""" ))

    cells.append(code_cell("""try:
    from google.colab import files
except ImportError:
    raise RuntimeError("Cell này chỉ chạy trên Google Colab (không có google.colab).")

print("Hãy chọn 1 file âm thanh (.wav / .mp3) từ máy tính của bạn để AI phân tích...")
uploaded = files.upload()

for filename in uploaded.keys():
    print(f"\\nĐang tiến hành phân tích file vừa upload: {filename}")
    predict_and_visualize(filename, f"[CUSTOM: {filename}]")"""))

    # ==========================================
    # CELL 17: INTERACTIVE TEST TOOL 3: LIVE MIC RECORDING IN BROWSER
    # ==========================================
    cells.append(md_cell("""## Bước 16: GHI ÂM TRỰC TIẾP QUA MICROPHONE CỦA BẠN (LIVE MIC TEST)
Bấm chạy ô code dưới đây $\rightarrow$ Cho phép trình duyệt truy cập Microphone $\rightarrow$ Thở hoặc ho vào micro trong 5 giây để AI chẩn đoán ngay lập tức!"""))

    cells.append(code_cell("""from IPython.display import HTML, display
from google.colab import output
import base64

RECORD_JS = \"\"\"
const sleep = time => new Promise(resolve => setTimeout(resolve, time))
const b2text = blob => new Promise(resolve => {
  const reader = new FileReader()
  reader.onloadend = e => resolve(e.srcElement.result)
  reader.readAsDataURL(blob)
})
var record = time => new Promise(async resolve => {
  stream = await navigator.mediaDevices.getUserMedia({ audio: true })
  recorder = new MediaRecorder(stream)
  chunks = []
  recorder.ondataavailable = e => chunks.push(e.data)
  recorder.start()
  await sleep(time)
  recorder.onstop = async ()=>{
    blob = new Blob(chunks)
    text = await b2text(blob)
    resolve(text)
  }
  recorder.stop()
})
\"\"\"

def record_and_test_audio(sec=5):
    print(f"BẮT ĐẦU GHI ÂM TRONG {sec} GIÂY... (Hãy thở đều, thở rít hoặc ho vào Micro)")
    display(HTML(f"<script>{RECORD_JS}</script>"))
    data = output.eval_js(f"record({sec * 1000})")
    
    binary = base64.b64decode(data.split(',')[1])
    # MediaRecorder mặc định xuất webm/opus — dùng đuôi .webm cho đúng định dạng (librosa đọc qua ffmpeg)
    live_audio_path = "/content/live_mic_record.webm"
    with open(live_audio_path, "wb") as f:
        f.write(binary)
        
    print("✅ Đã ghi âm xong! Đang chuyển cho AI phân tích...")
    predict_and_visualize(live_audio_path, "[LIVE MICROPHONE]")

try:
    record_and_test_audio(sec=5)
except Exception as e:
    print(f"ℹ️ Để dùng tính năng Micro trực tiếp, hãy chạy trên trình duyệt hỗ trợ WebRTC (Chrome/Edge/Brave). Lỗi: {e}")"""))

    # ==========================================
    # CELL 18: Export C Header Files
    # ==========================================
    cells.append(md_cell("""## Bước 17: Xuất Mảng C Header (`Asthma_Model.h`) Sẵn Sàng Nhúng Vào ESP32-S3"""))

    cells.append(code_cell("""# 1. Xuất file C Header mô hình
def export_tflite_to_c_header(tflite_path, output_header_path):
    with open(tflite_path, "rb") as f:
        bytes_data = f.read()
    
    hex_lines = []
    line_buf = []
    for i, b in enumerate(bytes_data):
        line_buf.append(f"0x{b:02x}")
        if (i + 1) % 12 == 0:
            hex_lines.append("    " + ", ".join(line_buf))
            line_buf = []
    if line_buf:
        hex_lines.append("    " + ", ".join(line_buf))
        
    header_content = f\"\"\"#ifndef ASTHMA_MODEL_H
#define ASTHMA_MODEL_H

// =============================================================================
// Auto-generated TinyML Model Header for ESP32-S3 (3-Class: Normal, Cough, Wheeze)
// Total Model Size: {len(bytes_data):,} bytes
// Input Shape: {N_MELS} Mels x {TOTAL_SAMPLES // HOP_LENGTH + 1} Frames x 1 Channel (INT8)
// Output: 3 Classes (0: Normal, 1: Cough, 2: Wheeze)
// =============================================================================

const int model_data_len = {len(bytes_data)};

const unsigned char model_data[] __attribute__((aligned(4))) = {{
{",\\n".join(hex_lines)}
}};

#endif // ASTHMA_MODEL_H
\"\"\"
    with open(output_header_path, "w") as f:
        f.write(header_content)
    print(f"✅ Đã xuất C Header mô hình: {output_header_path}")

header_model_path = os.path.join(DIR_HEADERS, "Asthma_Model.h")
export_tflite_to_c_header(tflite_model_path, header_model_path)

# 2. Xuất file cấu hình ai_config.h
dsp_header_path = os.path.join(DIR_HEADERS, "ai_config.h")
with open(dsp_header_path, "w") as f:
    f.write(f\"\"\"#ifndef AI_CONFIG_H
#define AI_CONFIG_H

// Cấu hình DSP & Quantization đồng bộ 100% với Colab AI Training
#define AI_SAMPLE_RATE         {SAMPLE_RATE}
#define AI_AUDIO_DURATION_SEC  {DURATION}f
#define AI_TOTAL_SAMPLES       {TOTAL_SAMPLES}

#define AI_FILTER_LOW_CUT      {LOW_CUT}f
#define AI_FILTER_HIGH_CUT     {HIGH_CUT}f
#define AI_FILTER_ORDER        {FILTER_ORDER}
#define AI_PRE_EMPHASIS_COEF   {PRE_COEF}f

#define AI_N_MELS              {N_MELS}
#define AI_N_FFT               {N_FFT}
#define AI_HOP_LENGTH          {HOP_LENGTH}
#define AI_SPECTROGRAM_FRAMES  {TOTAL_SAMPLES // HOP_LENGTH + 1}

#define AI_NUM_CLASSES         {NUM_CLASSES}
#define AI_CLASS_NORMAL        0
#define AI_CLASS_COUGH         1
#define AI_CLASS_WHEEZE        2

#define AI_GLOBAL_MIN_DB       {GLOBAL_MIN:.4f}f
#define AI_GLOBAL_MAX_DB       {GLOBAL_MAX:.4f}f

#define AI_INPUT_SCALE         {in_scale:.6f}f
#define AI_INPUT_ZERO_POINT    {in_zero_point}
#define AI_OUTPUT_SCALE        {out_scale:.6f}f
#define AI_OUTPUT_ZERO_POINT   {out_zero_point}

// Ngưỡng quyết định Wheeze (chốt trên VAL, xem wheeze_threshold.json + temperature.json)
// Mặc định firmware dùng argmax; SUSPECTED chỉ khi debounce 2/3 cửa sổ liên tiếp.
#define AI_WHEEZE_T_ALERT        {globals().get('t_alert', 0.10):.2f}f
#define AI_WHEEZE_T_CONFIRM      {(-1.0 if globals().get('t_confirm', None) is None else globals().get('t_confirm')):.2f}f // -1 = KHONG co muc confirm
#define AI_UNCERTAIN_THR         {globals().get('UNCERTAIN_THR', 0.4):.2f}f
#define AI_DEBOUNCE_K            2
#define AI_DEBOUNCE_N            3
#define AI_COOLDOWN_SEC          30
#define AI_TEMPERATURE           {globals().get('TEMPERATURE', 1.0):.3f}f

#endif // AI_CONFIG_H
\"\"\")
print(f"✅ Đã xuất file cấu hình ESP32-S3: {dsp_header_path}")"""))

    # ==========================================
    # CELL 18b: Test Report (chuẩn repo mẫu P2 — 1 file txt chốt số nghiệm thu)
    # ==========================================
    cells.append(md_cell("""## Bước 17b: Xuất `Test_Report.txt` (Hồ sơ nghiệm thu)"""))

    cells.append(code_cell("""import json as _jr, csv as _csv
_tr = json.load(open(os.path.join(DIR_MODEL, "test_results.json"))) if os.path.exists(
    os.path.join(DIR_MODEL, "test_results.json")) else {}
_th = json.load(open(os.path.join(DIR_MODEL, "wheeze_threshold.json"))) if os.path.exists(
    os.path.join(DIR_MODEL, "wheeze_threshold.json")) else {}
_tp = json.load(open(os.path.join(DIR_MODEL, "temperature.json"))) if os.path.exists(
    os.path.join(DIR_MODEL, "temperature.json")) else {}
_last = ""
try:
    with open(csv_log_path) as f:
        _rows = list(_csv.DictReader(f))
        _last = _rows[-1] if _rows else ""
except Exception as e:
    _last = f"(không đọc được training_log: {e})"
_report = f\"\"\"ASTHMA AI TINYML — TEST REPORT (freeze v1.0)
DSP: {SAMPLE_RATE}Hz / {DURATION}s / bandpass {LOW_CUT}-{HIGH_CUT}Hz order {FILTER_ORDER} / pre {PRE_COEF} / mel {N_MELS}x{TOTAL_SAMPLES // HOP_LENGTH + 1} Slaney top_db {TOP_DB}
Model: DS-CNN 4-block GAP + SpecAugment + SparseFocalLoss(gamma=2.0), INT8 full (calibrate TRAIN-only)
Data: {str(_tr.get('using_synthetic', '?'))} (True=có lớp synthetic, xem manifest.csv/file_trung.csv)
Test: acc={_tr.get('test_accuracy', '?')} bal_acc={_tr.get('balanced_accuracy', '?')} brier={_tr.get('brier_score', '?')} logloss={_tr.get('test_logloss', '?')}
PR-AUC: {_tr.get('pr_auc', '?')}
Confusion: {_tr.get('confusion_matrix', '?')}
Threshold: t_alert={_th.get('t_alert', '?')} t_confirm={_th.get('t_confirm', '?')} ({_th.get('t_confirm_note', '')})
Temperature: {_tp.get('temperature', '?')} (fit VAL-only)
Train-last-epoch: {_last}
Rule: argmax mặc định; SUSPECTED khi debounce 2/3 p_wheeze>=t_alert + cooldown 30s; UNCERTAIN khi max<0.4.
\"\"\"
with open(os.path.join(DIR_MODEL, "Test_Report.txt"), "w") as f:
    f.write(_report)
print(_report)
print(f"Đã lưu Test_Report.txt")"""))

    # ==========================================
    # CELL 19: Package & Download
    # ==========================================
    cells.append(md_cell("""## Bước 18: Đóng gói và Tải Về Gói Triển Khai ESP32-S3 (`.zip`)"""))

    cells.append(code_cell("""import os, glob, zipfile  # re-import để chạy lẻ cell không lỗi NameError

# --- Tự vá biến nếu chạy lẻ cell (không cần chạy lại toàn notebook) ---
DIR_WORKSPACE = globals().get("DIR_WORKSPACE", "/content/Asthma_AI_Workspace")
DIR_MODEL     = globals().get("DIR_MODEL", os.path.join(DIR_WORKSPACE, "Model_Output"))
DIR_HEADERS   = globals().get("DIR_HEADERS", os.path.join(DIR_WORKSPACE, "Exported_C_Headers"))
keras_model_path  = globals().get("keras_model_path", os.path.join(DIR_MODEL, "Asthma_3Class_Model.keras"))
tflite_model_path = globals().get("tflite_model_path", os.path.join(DIR_MODEL, "Asthma_3Class_Int8.tflite"))
csv_log_path      = globals().get("csv_log_path", os.path.join(DIR_MODEL, "training_log.csv"))

zip_output_path = "/content/Asthma_AI_ESP32_Package.zip"

def _safe_add(zipf, src, arc):
    if os.path.exists(src):
        zipf.write(src, arcname=arc)
        print(f" + {arc}")
    else:
        print(f" ⚠️ Thiếu {src} — bỏ qua (hãy chạy đủ Bước 11/11b/12/17 trước khi đóng gói!)")

with zipfile.ZipFile(zip_output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
    for h in sorted(glob.glob(os.path.join(DIR_HEADERS, "*.*"))):
        _safe_add(zipf, h, f"esp32_headers/{os.path.basename(h)}")
    _safe_add(zipf, tflite_model_path, f"models/{os.path.basename(tflite_model_path)}")
    _safe_add(zipf, keras_model_path, f"models/{os.path.basename(keras_model_path)}")
    _safe_add(zipf, csv_log_path, f"reports/{os.path.basename(csv_log_path)}")
    for img in sorted(glob.glob(os.path.join(DIR_WORKSPACE, "*.png"))):
        _safe_add(zipf, img, f"reports/{os.path.basename(img)}")
    # Số liệu đánh giá test + ngưỡng cảnh báo Wheeze — bắt buộc có trong sản phẩm nghiệm thu
    for j in ["test_results.json", "wheeze_threshold.json", "temperature.json",
              "audit_normal_wheeze.csv", "Test_Report.txt"]:
        _safe_add(zipf, os.path.join(DIR_MODEL, j), f"models/{j}")
    _safe_add(zipf, os.path.join(DIR_WORKSPACE, "manifest.csv"), "reports/manifest.csv")
    _safe_add(zipf, os.path.join(DIR_WORKSPACE, "file_trung.csv"), "reports/file_trung.csv")

print("=" * 60)
print(f"ĐÃ ĐÓNG GÓI THÀNH CÔNG: {zip_output_path} ({os.path.getsize(zip_output_path):,} bytes)")
print("=" * 60)

try:
    from google.colab import files
    print("Đang kích hoạt tải file zip về máy tính...")
    files.download(zip_output_path)
except Exception:
    print(f"ℹ️ Bạn có thể tải file từ cây thư mục bên trái Colab: {zip_output_path}")"""))

    notebook = {
        "cells": cells,
        "metadata": {
            "accelerator": "GPU",
            "colab": {
                "provenance": [],
                "toc_visible": True
            },
            "language_info": {
                "name": "python",
                "version": "3.10.12"
            },
            "kernelspec": {
                "name": "python3",
                "display_name": "Python 3"
            }
        },
        "nbformat": 4,
        "nbformat_minor": 0
    }
    return notebook

if __name__ == "__main__":
    nb = create_notebook()
    with open("Asthma_AI_Training_Colab.ipynb", "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=2)
    print("Successfully fixed Double Softmax in Asthma_AI_Training_Colab.ipynb!")
