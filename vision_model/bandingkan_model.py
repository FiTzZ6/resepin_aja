"""
EVALUASI DATA UJI - SEMUA MODEL SEKALIGUS
EfficientNetB0, EfficientNetV2B0, dan ResNet50 diuji pada 776 gambar uji yang sama
dengan metrik yang sama, lalu dirangkum dalam satu tabel perbandingan.

Jalankan:
    python evaluasi_semua_model.py

Hasil di folder hasil_perbandingan/:
- tabel_perbandingan.csv        -> ringkasan ketiga model (untuk Tabel Bab IV)
- f1_per_kelas.csv              -> F1-score tiap kelas untuk ketiga model
- laporan_<model>.txt           -> laporan klasifikasi lengkap per model
- cm_<model>.png                -> confusion matrix besar per model (300 dpi)
- grafik_perbandingan.png       -> grafik batang akurasi, F1, parameter, waktu prediksi
"""

import os
import csv
import time
from collections import Counter

import numpy as np
import tensorflow as tf
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns
from tensorflow.keras.preprocessing.image import ImageDataGenerator
from tensorflow.keras.applications.resnet50 import preprocess_input as resnet_preprocess
from sklearn.metrics import (accuracy_score, classification_report,
                             confusion_matrix, precision_recall_fscore_support)

# ==========================================================
# KONFIGURASI
# ==========================================================
MODELS = {
    # nama: (path model, preprocessing; None = piksel 0-255 tanpa diubah)
    "EfficientNetB0": ("model/efficientnetb0_baru_final_tanpa_augmentasi.keras", None),
    "EfficientNetV2B0": ("model/efficientnetv2b0_final_tanpa_augmentasi.keras", None),
    "ResNet50": ("model/resnet50_final_tanpa_augmentasi.keras", resnet_preprocess),
}

TEST_DIR = "dataset/dataset_baru_7sep_bersih/test"   # sesuaikan jika berbeda
IMG_SIZE = (224, 224)
BATCH_SIZE = 32
N_TIMING = 30          # jumlah gambar untuk mengukur waktu prediksi
OUT_DIR = "hasil_perbandingan"
os.makedirs(OUT_DIR, exist_ok=True)


def save_confusion_matrix(y_true, y_pred, names, title, path):
    cm = confusion_matrix(y_true, y_pred, labels=range(len(names)))
    plt.figure(figsize=(22, 19))
    ax = sns.heatmap(cm, annot=True, fmt="d", cmap="Blues",
                     xticklabels=names, yticklabels=names,
                     linewidths=0.4, linecolor="white", annot_kws={"size": 11})
    for t_ in ax.texts:
        if t_.get_text() == "0":
            t_.set_text("")
    plt.title(title, fontsize=20, fontweight="bold", pad=20)
    plt.xlabel("Kelas Prediksi", fontsize=16, labelpad=12)
    plt.ylabel("Kelas Aktual", fontsize=16, labelpad=12)
    plt.xticks(rotation=60, ha="right", fontsize=13)
    plt.yticks(rotation=0, fontsize=13)
    plt.tight_layout()
    plt.savefig(path, dpi=300, bbox_inches="tight")
    plt.close()


rows = []
f1_per_class = {}
names = None

for model_name, (model_path, prep) in MODELS.items():
    print("\n" + "=" * 60)
    print(f"MENGEVALUASI: {model_name}")
    print("=" * 60)

    if not os.path.isfile(model_path):
        print(f"[LEWATI] File model tidak ditemukan: {model_path}")
        continue

    model = tf.keras.models.load_model(model_path)
    test_data = ImageDataGenerator(preprocessing_function=prep).flow_from_directory(
        TEST_DIR, target_size=IMG_SIZE, batch_size=BATCH_SIZE,
        class_mode="categorical", shuffle=False)
    cur_names = [k for k, _ in sorted(test_data.class_indices.items(), key=lambda kv: kv[1])]
    if names is None:
        names = cur_names
    assert cur_names == names, "Urutan kelas berbeda antar model!"

    # loss dan prediksi
    loss, _ = model.evaluate(test_data, verbose=1)
    test_data.reset()
    y_pred = model.predict(test_data, verbose=1).argmax(axis=1)
    y_true = test_data.classes

    acc = accuracy_score(y_true, y_pred)
    pw, rw, fw, _ = precision_recall_fscore_support(y_true, y_pred, average="weighted", zero_division=0)
    pm, rm, fm, _ = precision_recall_fscore_support(y_true, y_pred, average="macro", zero_division=0)
    _, _, f1_cls, _ = precision_recall_fscore_support(y_true, y_pred, labels=range(len(names)), zero_division=0)
    f1_per_class[model_name] = f1_cls

    # waktu prediksi per gambar (CPU/GPU yang sedang dipakai)
    test_data.reset()
    x_batch, _ = next(test_data)
    model.predict(x_batch[:1], verbose=0)  # pemanasan
    n = min(N_TIMING, len(x_batch))
    t = time.perf_counter()
    for img in x_batch[:n]:
        model.predict(img[None, ...], verbose=0)
    ms = 1000 * (time.perf_counter() - t) / n

    benar = int((y_true == y_pred).sum())
    print(f"\n   Prediksi benar      : {benar}/{len(y_true)}")
    print(f"   Akurasi             : {acc * 100:.2f}%")
    print(f"   Loss                : {loss:.4f}")
    print(f"   Precision (weighted): {pw * 100:.2f}%   (macro: {pm * 100:.2f}%)")
    print(f"   Recall    (weighted): {rw * 100:.2f}%   (macro: {rm * 100:.2f}%)")
    print(f"   F1-Score  (weighted): {fw * 100:.2f}%   (macro: {fm * 100:.2f}%)")
    print(f"   Jumlah parameter    : {model.count_params():,}")
    print(f"   Waktu prediksi      : {ms:.1f} ms per gambar")

    report = classification_report(y_true, y_pred, target_names=names, digits=3, zero_division=0)
    with open(os.path.join(OUT_DIR, f"laporan_{model_name}.txt"), "w", encoding="utf-8") as f:
        f.write(f"{model_name}\nAkurasi {acc * 100:.2f}% | Loss {loss:.4f}\n\n{report}")

    save_confusion_matrix(y_true, y_pred, names,
                          f"Confusion Matrix {model_name} pada Data Uji (Akurasi {acc * 100:.2f}%)",
                          os.path.join(OUT_DIR, f"cm_{model_name}.png"))

    pairs = Counter((names[a], names[p]) for a, p in zip(y_true, y_pred) if a != p)
    print("\n   Kesalahan terbanyak (sebenarnya -> prediksi):")
    for (a, p), k in pairs.most_common(10):
        print(f"     {a} -> {p}: {k}x")

    rows.append({
        "model": model_name,
        "parameter": model.count_params(),
        "parameter_juta": round(model.count_params() / 1e6, 2),
        "benar": f"{benar}/{len(y_true)}",
        "akurasi_%": round(acc * 100, 2),
        "precision_w_%": round(pw * 100, 2),
        "recall_w_%": round(rw * 100, 2),
        "f1_w_%": round(fw * 100, 2),
        "precision_macro_%": round(pm * 100, 2),
        "recall_macro_%": round(rm * 100, 2),
        "f1_macro_%": round(fm * 100, 2),
        "loss": round(loss, 4),
        "ms_per_gambar": round(ms, 1),
        "kesalahan_teratas": "; ".join(f"{a}->{p} ({k})" for (a, p), k in pairs.most_common(5)),
    })

    del model
    tf.keras.backend.clear_session()

# ==========================================================
# TABEL PERBANDINGAN
# ==========================================================
if not rows:
    raise SystemExit("Tidak ada model yang berhasil dievaluasi.")

with open(os.path.join(OUT_DIR, "tabel_perbandingan.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

with open(os.path.join(OUT_DIR, "f1_per_kelas.csv"), "w", newline="", encoding="utf-8-sig") as f:
    w = csv.writer(f)
    w.writerow(["kelas"] + list(f1_per_class.keys()))
    for i, k in enumerate(names):
        w.writerow([k] + [round(float(v[i]), 3) for v in f1_per_class.values()])

print("\n\n" + "=" * 96)
print("TABEL PERBANDINGAN MODEL PADA DATA UJI")
print("=" * 96)
print(f"{'Model':<18}{'Parameter':>12}{'Benar':>10}{'Akurasi':>10}{'Precision':>11}"
      f"{'Recall':>9}{'F1':>9}{'Loss':>9}{'ms/gbr':>9}")
for r in rows:
    print(f"{r['model']:<18}{r['parameter_juta']:>10.2f} jt{r['benar']:>10}{r['akurasi_%']:>9.2f}%"
          f"{r['precision_w_%']:>10.2f}%{r['recall_w_%']:>8.2f}%{r['f1_w_%']:>8.2f}%"
          f"{r['loss']:>9.4f}{r['ms_per_gambar']:>9.1f}")
print("(precision, recall, F1 = weighted average)")

# ==========================================================
# GRAFIK PERBANDINGAN
# ==========================================================
labels = [r["model"] for r in rows]
colors = ["#B3122B", "#C9922A", "#2E7D5B"][:len(rows)]
panels = [
    ("Akurasi (%)", [r["akurasi_%"] for r in rows], "{:.2f}%"),
    ("F1-score berbobot (%)", [r["f1_w_%"] for r in rows], "{:.2f}%"),
    ("Jumlah parameter (juta)", [r["parameter_juta"] for r in rows], "{:.2f} jt"),
    ("Waktu prediksi (ms/gambar)", [r["ms_per_gambar"] for r in rows], "{:.1f} ms"),
]
fig, axes = plt.subplots(1, 4, figsize=(20, 5.5))
for ax, (title, vals, fmt) in zip(axes, panels):
    bars = ax.bar(labels, vals, color=colors)
    ax.set_title(title, fontsize=14, fontweight="bold")
    ax.tick_params(axis="x", labelsize=11, rotation=15)
    for b, v in zip(bars, vals):
        ax.text(b.get_x() + b.get_width() / 2, b.get_height(), fmt.format(v),
                ha="center", va="bottom", fontsize=11)
    ax.spines[["top", "right"]].set_visible(False)
    if "%" in title:
        ax.set_ylim(min(vals) - 5, 100)
plt.tight_layout()
plt.savefig(os.path.join(OUT_DIR, "grafik_perbandingan.png"), dpi=300, bbox_inches="tight")
plt.close()

print(f"\nSemua hasil tersimpan di folder: {OUT_DIR}/")