"""
=============================================================================
Module: train_pipeline.py
Mục đích: Huấn luyện mô hình DS-CNN (Depthwise Separable CNN) 3 lớp:
  0: Normal (Bình thường / Tạp âm)
  1: Cough (Tiếng ho từ Coswara)
  2: Wheeze (Tiếng thở rít hen từ ICBHI)
và thực hiện lượng tử hóa INT8 (Post-Training Quantization) cho TinyML ESP32-S3
=============================================================================
"""

import os
import glob
import random
import numpy as np
import tensorflow as tf
from tensorflow.keras import layers, models, callbacks
from sklearn.model_selection import train_test_split
from sklearn.utils.class_weight import compute_class_weight
from sklearn.metrics import classification_report, confusion_matrix
import matplotlib.pyplot as plt

from dsp_utils import (
    process_audio_file, SAMPLE_RATE, DURATION, TOTAL_SAMPLES,
    N_MELS, HOP_LENGTH, LOW_CUT, HIGH_CUT
)

# Cố định Seed
SEED = 42
random.seed(SEED)
np.random.seed(SEED)
tf.random.set_seed(SEED)

def build_ds_cnn_model(input_shape=(N_MELS, TOTAL_SAMPLES // HOP_LENGTH + 1, 1), num_classes=3):
    """DS-CNN 4 block đồng bộ với notebook Colab (Asthma_3Class_DS_CNN).
    Lưu ý: bản repo cũ 3 block đã lỗi thời — đã nâng lên 4 block + SpatialDropout
    để khớp checkpoint Train_last (val_loss tốt nhất epoch 36: 0.3273)."""
    model = models.Sequential([
        layers.Input(shape=input_shape, name="mel_input"),
        
        # Block 1
        layers.SeparableConv2D(16, (3, 3), padding='same', activation='relu', name="ds_conv_1"),
        layers.BatchNormalization(name="bn_1"),
        layers.MaxPooling2D((2, 2), name="pool_1"),
        
        # Block 2
        layers.SeparableConv2D(32, (3, 3), padding='same', activation='relu', name="ds_conv_2"),
        layers.BatchNormalization(name="bn_2"),
        layers.MaxPooling2D((2, 2), name="pool_2"),
        
        # Block 3
        layers.SeparableConv2D(64, (3, 3), padding='same', activation='relu', name="ds_conv_3"),
        layers.BatchNormalization(name="bn_3"),
        layers.MaxPooling2D((2, 2), name="pool_3"),

        # Block 4 (đồng bộ notebook — bản 3 block cũ thiếu, gây lệch tham số khi load .keras)
        layers.SeparableConv2D(96, (3, 3), padding='same', activation='relu', name="ds_conv_4"),
        layers.BatchNormalization(name="bn_4"),
        layers.MaxPooling2D((2, 2), name="pool_4"),
        layers.SpatialDropout2D(0.15, name="spatial_dropout"),

        # Classifier: GlobalAveragePooling thay Flatten (giảm ~500K tham số -> RAM/Flash ESP32 nhẹ hơn)
        layers.GlobalAveragePooling2D(name="gap"),
        layers.Dense(128, activation='relu', name="dense_fc"),
        layers.Dropout(0.25, name="dropout"),
        layers.Dense(num_classes, activation='softmax', name="output_softmax")
    ], name="Asthma_DS_CNN_TinyML")
    
    model.compile(
        optimizer=tf.keras.optimizers.Adam(learning_rate=1e-3),
        loss='sparse_categorical_crossentropy',
        metrics=['accuracy']
    )
    return model

def quantize_model_to_int8(model, X_train, Y_train, output_tflite_path, num_classes=3, X_val=None, Y_val=None):
    """Lượng tử hóa full-INT8. Calibrate CHỈ trên TRAIN (200 mẫu/lớp) — val/test là leak.
    Giữ tham số X_val/Y_val để tương thích ngược nhưng không dùng."""
    np.random.seed(SEED)
    X_calib, Y_calib = X_train, Y_train
    selected_indices = []
    for c_idx in range(num_classes):
        idx_class = np.where(Y_calib == c_idx)[0]
        chosen = np.random.choice(idx_class, min(200, len(idx_class)), replace=False)
        selected_indices.extend(chosen)
        
    np.random.shuffle(selected_indices)
    
    def representative_gen():
        for idx in selected_indices:
            yield [X_calib[idx:idx+1].astype(np.float32)]
            
    converter = tf.lite.TFLiteConverter.from_keras_model(model)
    converter.optimizations = [tf.lite.Optimize.DEFAULT]
    converter.representative_dataset = representative_gen
    converter.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    converter.inference_input_type = tf.int8
    converter.inference_output_type = tf.int8
    try:
        converter.experimental_new_quantizer = True
    except Exception:
        pass
    
    tflite_model = converter.convert()
    with open(output_tflite_path, "wb") as f:
        f.write(tflite_model)
        
    print(f"✅ Đã lưu TFLite INT8 model tại: {output_tflite_path} ({len(tflite_model):,} bytes)")
    return tflite_model

def convert_tflite_to_c_header(tflite_path, c_header_path):
    """Xuất file C Header mảng byte mô hình phẳng cho ESP32-S3"""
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
        
    body = ",\n".join(hex_lines)
    header_content = f"""#ifndef ASTHMA_MODEL_H
#define ASTHMA_MODEL_H

// Kich thuoc mo hinh TinyML: {len(bytes_data):,} bytes
const int model_data_len = {len(bytes_data)};

const unsigned char model_data[] __attribute__((aligned(4))) = {{
{body}
}};

#endif // ASTHMA_MODEL_H
"""
    with open(c_header_path, "w") as f:
        f.write(header_content)
    print(f"✅ Đã xuất C Header: {c_header_path}")


def stratified_calib_indices(Y_train, per_class=200, seed=SEED):
    """Calibration indices, stratified per class, TRAIN-only. Deterministic."""
    rng = np.random.RandomState(seed)
    Y_train = np.asarray(Y_train)
    selected = []
    for c in sorted(np.unique(Y_train).tolist()):
        pool = np.where(Y_train == c)[0]
        selected.extend(rng.choice(pool, min(per_class, len(pool)), replace=False).tolist())
    rng.shuffle(selected)
    return selected


def qat_finetune(model, X_train, Y_train, out_tflite, epochs=8, lr=1e-4):
    """Quantization-aware fine-tune from frozen float32. Train-only calibration.
    Runs on Colab (needs tensorflow-model-optimization); importable locally."""
    import numpy as np
    import tensorflow as tf
    import tensorflow_model_optimization as tfmot

    quantize_annotate = tfmot.quantization.keras.quantize_annotate_model
    quantize_apply = tfmot.quantization.keras.quantize_apply

    annotated = quantize_annotate(model)
    q_model = quantize_apply(annotated)
    q_model.compile(optimizer=tf.keras.optimizers.Adam(learning_rate=lr),
                    loss=model.loss, metrics=["accuracy"])
    q_model.fit(X_train, Y_train, epochs=epochs, batch_size=32, verbose=2)

    def rep():
        for i in stratified_calib_indices(Y_train):
            yield [X_train[i:i + 1].astype(np.float32)]  # caller passes TRAIN ONLY

    conv = tf.lite.TFLiteConverter.from_keras_model(q_model)
    conv.optimizations = [tf.lite.Optimize.DEFAULT]
    conv.representative_dataset = rep
    conv.target_spec.supported_ops = [tf.lite.OpsSet.TFLITE_BUILTINS_INT8]
    conv.inference_input_type = tf.int8
    conv.inference_output_type = tf.int8
    blob = conv.convert()
    with open(out_tflite, "wb") as f:
        f.write(blob)
    print(f"QAT INT8 saved: {out_tflite} ({len(blob):,} bytes)")
    return out_tflite

if __name__ == "__main__":
    print("Script huấn luyện AI phân loại âm thanh hô hấp 3 lớp sẵn sàng.")
