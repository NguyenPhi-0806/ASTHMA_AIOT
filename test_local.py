#!/usr/bin/env python3
"""Test model v2 (float32 .keras) tren file wav tu thu - chay local, khong can Colab.
Dung: report_build/.venv/bin/python test_local.py [thu_muc_dataset]
"""
import glob
import os
import sys

import librosa
import numpy as np
import tensorflow as tf
from scipy.signal import butter, sosfilt
from tensorflow.keras import layers

SR, DUR, TOTAL = 16000, 5.0, 80000
GMIN, GRANGE, TEMPERATURE = -80.0, 80.0, 0.7826
CLASS_NAMES = ["Normal", "Cough", "Wheeze"]
MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                           "Train_last", "models", "Asthma_3Class_Model.keras")


class SpecAugment(layers.Layer):
    def __init__(self, freq_mask=2, time_mask=2, **kwargs):
        super().__init__(**kwargs)
        self.freq_mask = freq_mask
        self.time_mask = time_mask

    def call(self, inputs, training=None):
        return inputs  # inference: tat mask

    def get_config(self):
        c = super().get_config()
        c.update({"freq_mask": self.freq_mask, "time_mask": self.time_mask})
        return c


try:
    _reg = tf.keras.saving.register_keras_serializable
except AttributeError:
    _reg = tf.keras.utils.register_keras_serializable


@_reg(package="Asthma")
class SparseFocalLoss(tf.keras.losses.Loss):
    def __init__(self, gamma=2.0, **kwargs):
        super().__init__(**kwargs)
        self.gamma = gamma

    def call(self, y_true, y_pred):
        y_true = tf.cast(tf.reshape(y_true, [-1]), tf.int32)
        ce = tf.keras.losses.sparse_categorical_crossentropy(y_true, y_pred)
        pt = tf.reduce_sum(y_pred * tf.one_hot(y_true, depth=3), axis=-1)
        pt = tf.clip_by_value(pt, 1e-7, 1.0)
        return ce * tf.pow(1.0 - pt, self.gamma)

    def get_config(self):
        c = super().get_config()
        c.update({"gamma": self.gamma})
        return c


def mel_of(wv):
    y = librosa.util.fix_length(wv, size=TOTAL)
    y = librosa.util.normalize(y)
    sos = butter(5, [100 / 8000, 2000 / 8000], btype="band", output="sos")
    y = sosfilt(sos, y)
    y = np.append(y[0], y[1:] - 0.97 * y[:-1])
    m = librosa.feature.melspectrogram(y=y, sr=SR, n_fft=1024, hop_length=625,
                                       n_mels=64, fmin=100, fmax=2000,
                                       htk=False, norm="slaney")
    return librosa.power_to_db(m, ref=np.max, top_db=80.0)


def main(root):
    model = tf.keras.models.load_model(
        MODEL_PATH,
        custom_objects={"SpecAugment": SpecAugment,
                        "SparseFocalLoss": SparseFocalLoss},
        compile=False)
    print("Model v2 da load.")
    files = sorted(glob.glob(os.path.join(root, "**", "*.wav"), recursive=True))
    if not files:
        print("Khong thay file wav trong", root)
        return
    for p in files:
        y, _ = librosa.load(p, sr=SR)
        wins = [y[i * TOTAL:(i + 1) * TOTAL] for i in range(max(1, len(y) // TOTAL))]
        votes = []
        for wv in wins:
            mel = mel_of(wv)
            mn = np.clip((mel - GMIN) / GRANGE, 0, 1)[np.newaxis, ..., np.newaxis].astype(np.float32)
            prob = model.predict(mn, verbose=0)[0]
            l = np.log(np.clip(prob, 1e-7, 1.0)) / TEMPERATURE
            e = np.exp(l - l.max())
            e /= e.sum()
            votes.append(e)
        avg = np.mean(votes, axis=0)
        i = int(np.argmax(avg))
        tag = "" if len(wins) == 1 else f" [{len(wins)} cua so, Cough cao nhat {max(v[1] for v in votes)*100:.1f}%]"
        print(f"{os.path.basename(p)}: {CLASS_NAMES[i]} "
              f"(N={avg[0]*100:.1f}% C={avg[1]*100:.1f}% W={avg[2]*100:.1f}%){tag}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "ASTHMA_AIOT/dataset")
