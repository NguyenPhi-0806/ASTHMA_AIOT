"""Model Architecture Definition & Analysis for Asthma AI TinyML (ESP32-S3).

Model: DS-CNN (Depthwise Separable Convolutional Neural Network)
Target Device: ESP32-S3 (TensorFlow Lite for Microcontrollers - TFLM)
Input: Log-mel spectrogram [Batch, 64 mel bins, 129 time frames, 1 channel]
Outputs:
  1. output_softmax: [Batch, 3] -> (0: Normal, 1: Cough, 2: Wheeze)
  2. output_wheeze:  [Batch, 1] -> Sigmoid wheeze probability (calibrated via Platt)
"""

import os
os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
import tensorflow as tf
from tensorflow.keras import layers, models


def build_asthma_model(input_shape=(64, 129, 1), name="Asthma_v9"):
    """Constructs the DS-CNN multi-head architecture."""
    inp = layers.Input(shape=input_shape, name="mel_input")
    x = inp

    # 4 Separable Convolutional Blocks
    filters = (16, 32, 64, 96)
    for f in filters:
        x = layers.SeparableConv2D(f, kernel_size=3, padding="same", activation="relu")(x)
        x = layers.BatchNormalization()(x)
        x = layers.MaxPooling2D(pool_size=2)(x)

    x = layers.SpatialDropout2D(0.15)(x)
    x = layers.GlobalAveragePooling2D()(x)
    x = layers.Dense(128, activation="relu")(x)
    x = layers.Dropout(0.25)(x)

    # Multi-head outputs
    out_softmax = layers.Dense(3, activation="softmax", name="output_softmax")(x)
    out_wheeze = layers.Dense(1, activation="sigmoid", name="output_wheeze")(x)

    model = models.Model(inputs=inp, outputs=[out_softmax, out_wheeze], name=name)
    return model


if __name__ == "__main__":
    model = build_asthma_model()
    model.summary()

    total_params = model.count_params()
    trainable_params = sum([tf.size(w).numpy() for w in model.trainable_weights])
    non_trainable_params = total_params - trainable_params

    print("\n=== Model Size Statistics ===")
    print(f"Total Parameters:        {total_params:,}")
    print(f"Trainable Parameters:    {trainable_params:,}")
    print(f"Non-trainable params:    {non_trainable_params:,}")
    print(f"Float32 Memory Footprint: {total_params * 4 / 1024:.2f} KB")
    print(f"INT8 Quantized Size:     ~{total_params / 1024:.2f} KB (estimated weights)")
