"""
REVISI 2 - CONFUSION MATRIX DIPERBESAR
Membuat ulang confusion matrix EfficientNetB0 (32 kelas) pada data uji
dengan ukuran besar dan nama kelas yang terbaca jelas.

Hasil:
- cm_efficientnetb0_jumlah.png  : isi sel = jumlah gambar
- cm_efficientnetb0_persen.png  : isi sel = persentase per baris (recall per kelas)
Keduanya 300 dpi, cukup tajam untuk satu halaman penuh di Word.
"""

import numpy as np
import tensorflow as tf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from sklearn.metrics import confusion_matrix, accuracy_score

MODEL_PATH = "model/efficientnetb0_baru_final_tanpa_augmentasi.keras"
TEST_DIR = "dataset/dataset_baru_7sep_bersih/test"

model = tf.keras.models.load_model(MODEL_PATH)
test = ImageDataGenerator().flow_from_directory(  # tanpa /255, sama seperti pelatihan
    TEST_DIR, target_size=(224, 224), batch_size=32,
    class_mode="categorical", shuffle=False)

y_true = test.classes
y_pred = model.predict(test, verbose=1).argmax(axis=1)
names = [k for k, _ in sorted(test.class_indices.items(), key=lambda kv: kv[1])]
acc = accuracy_score(y_true, y_pred)
print(f"Akurasi: {acc * 100:.2f}%  ({(y_true == y_pred).sum()}/{len(y_true)})")

cm = confusion_matrix(y_true, y_pred, labels=range(len(names)))
cm_pct = cm / cm.sum(axis=1, keepdims=True) * 100


def plot(data, fmt, cmap, title, path, cbar_label):
    plt.figure(figsize=(22, 19))
    ax = sns.heatmap(data, annot=True, fmt=fmt, cmap=cmap,
                     xticklabels=names, yticklabels=names,
                     linewidths=0.4, linecolor="white",
                     annot_kws={"size": 11},
                     cbar_kws={"label": cbar_label, "shrink": 0.8})
    # sel bernilai 0 dikosongkan supaya diagonal dan kesalahan lebih menonjol
    for t in ax.texts:
        if t.get_text() in ("0", "0.0"):
            t.set_text("")
    plt.title(title, fontsize=20, fontweight="bold", pad=20)
    plt.xlabel("Kelas Prediksi", fontsize=16, labelpad=12)
    plt.ylabel("Kelas Aktual", fontsize=16, labelpad=12)
    plt.xticks(rotation=60, ha="right", fontsize=13)
    plt.yticks(rotation=0, fontsize=13)
    plt.tight_layout()
    plt.savefig(path, dpi=300, bbox_inches="tight")
    plt.close()
    print("Tersimpan:", path)


plot(cm, "d", "Blues",
     f"Confusion Matrix EfficientNetB0 pada Data Uji (Akurasi {acc * 100:.2f}%)",
     "cm_efficientnetb0_jumlah.png", "Jumlah gambar")
plot(cm_pct, ".0f", "Blues",
     "Confusion Matrix EfficientNetB0 (% per Kelas Aktual)",
     "cm_efficientnetb0_persen.png", "Persentase (%)")