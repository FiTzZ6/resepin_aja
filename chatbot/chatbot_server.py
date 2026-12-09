from flask import Flask, request, jsonify
from tensorflow.keras.models import load_model
import nltk, numpy as np, json, pickle, random
import sys,os


# Tambahkan path vision_model supaya bisa diimport
sys.path.append(os.path.join(os.path.dirname(__file__), "../vision_model"))

from predict_image import predict_food_image
from nltk.stem import WordNetLemmatizer
import mysql.connector
import re
import datetime
from urllib.parse import urlencode


app = Flask(__name__)
lemmatizer = WordNetLemmatizer()

# --- Load model dan data NLP ---
MODEL_PATH = os.path.join(os.path.dirname(__file__), "model", "model.keras")
try:
    model = load_model(MODEL_PATH)
    print("Model berhasil dimuat!")
except Exception as e:
    model = None
    print(f"Error saat load model: {e}")
intents = json.loads(open("dataset/intents.json", encoding="utf-8").read())
words = pickle.load(open("model/words.pkl", "rb"))
classes = pickle.load(open("model/classes.pkl", "rb"))

# --- Koneksi MySQL ---
db = mysql.connector.connect(
    host="localhost", user="root", password="", database="resepin_aja"
)
cursor = db.cursor(dictionary=True)


# ---------------------
# Helper URL & pencocokan kata
# ---------------------
def resep_url(params=None):
    """
    Bangun URL relatif ke halaman pencarian, mis. /resepcari?tgl_masak%5B%5D=cepat
    - Relatif (tanpa http://localhost:8000) → tetap jalan di 127.0.0.1, domain hosting, dll.
    - Nilai di-encode dengan benar (spasi, koma, dsb).
    - Nama parameter SAMA dengan filter di Search.vue → pill filter ikut menyala.
    """
    params = [(k, v) for k, v in (params or []) if v not in (None, "", [])]
    return "/resepcari" + (f"?{urlencode(params, doseq=True)}" if params else "")


def has_word(text, words):
    """True jika salah satu kata muncul sebagai kata utuh (bukan potongan kata).
    Contoh: 'lama' tidak cocok dengan 'selamat', 'ada' tidak cocok dengan 'padang'."""
    return any(re.search(rf"\b{re.escape(w)}\b", text) for w in words)


def rating_range(min_r, max_r):
    """min 3, max 5 → ['3','4','5'] (dipakai sebagai rating[] agar pill rating menyala)"""
    lo, hi = max(0, min(min_r, max_r)), min(5, max(min_r, max_r))
    return [str(r) for r in range(lo, hi + 1)]


def kode_waktu_sekarang():
    """Sama persis dengan getWaktuConfig() di RecipeController.php"""
    h = datetime.datetime.now().hour
    if 5 <= h < 10:
        return "pagi"
    if 10 <= h < 15:
        return "siang"
    if 15 <= h < 18:
        return "sore"
    if 18 <= h < 22:
        return "malam"
    return "larut"


# ---------------------
# Fungsi Bantu NLP
# ---------------------
def clean_up_sentence(sentence):
    sentence_words = nltk.word_tokenize(sentence)
    sentence_words = [lemmatizer.lemmatize(word.lower()) for word in sentence_words]
    return sentence_words


def bag_of_words(sentence, words):
    sentence_words = clean_up_sentence(sentence)
    bag = [0] * len(words)
    for s in sentence_words:
        for i, w in enumerate(words):
            if w == s:
                bag[i] = 1
    return np.array(bag)


def predict_class(sentence):
    bow = bag_of_words(sentence, words)
    res = model.predict(np.array([bow]))[0]
    ERROR_THRESHOLD = 0.25
    results = [[i, r] for i, r in enumerate(res) if r > ERROR_THRESHOLD]
    results.sort(key=lambda x: x[1], reverse=True)
    return [{"intent": classes[r[0]], "probability": str(r[1])} for r in results]


# ---------------------
# Kata yang BUKAN nama bahan (supaya "dengan rating tinggi" tidak dianggap bahan)
# ---------------------
KATA_BUKAN_BAHAN = [
    "rating", "bintang", "tinggi", "terendah", "rendah", "ke", "atas", "keatas", "minimal",
    "terbaik", "terenak", "enak", "terfavorit", "favorit",
    "cepat", "tercepat", "lama", "terlama", "mudah", "gampang", "praktis", "kilat", "singkat",
    "resep", "cari", "carikan", "tampilkan", "mau", "dong", "deh", "ya", "tolong",
    "makanan", "minuman", "ringan", "berat", "snack", "dessert",
    "rekomendasi", "pagi", "siang", "sore", "malam", "menit",
]


# ---------------------
# Ekstraksi bahan dari kalimat
# ---------------------
def extract_ingredients_from_message(msg):
    # Contoh input: "aku punya telur, bawang putih dan ayam"
    msg = msg.lower()

    # Pisah dulu berdasarkan koma
    parts = re.split(r"[,\n]", msg)

    bahan_list = []
    stopwords = [
        "aku",
        "saya",
        "punya",
        "bahan",
        "ada",
        "pakai",
        "gunakan",
        "menggunakan",
        "dan",
        "dengan",
        "yang",
        "nih",
        "ini",
    ] + KATA_BUKAN_BAHAN

    for part in parts:
        words = re.findall(r"[a-zA-Z0-9]+", part)
        # DIUBAH: buang stopword, kata filter (rating, cepat, minuman, ...) dan angka murni
        words = [w for w in words if w not in stopwords and not w.isdigit()]

        if len(words) > 0:
            bahan_list.append(" ".join(words))  # contoh: "bawang putih"

    return bahan_list


# ---------------------
# Cari resep dari bahan (lebih akurat + partial)
# ---------------------
def cari_resep_dari_bahan(bahan_list):
    bahan_list = [b.strip().lower() for b in bahan_list if b.strip()]
    if not bahan_list:
        return resep_url()

    exists_clauses = []
    params = []

    for bahan in bahan_list:
        # Ambil kata pertama sebagai bahan utama, contoh: 'telur ayam' -> 'telur'
        kata_utama = bahan.split()[0]

        exists_clauses.append(
            """
            EXISTS (
                SELECT 1 FROM bahan_resep br
                WHERE br.id_resep = r.id_resep
                AND (
                    LOWER(br.nama_bahan) = %s
                    OR LOWER(br.nama_bahan) LIKE %s
                )
            )
        """
        )
        params.append(kata_utama)  # exact match (telur)
        params.append(f"{kata_utama} %")  # like match (telur ayam, telur bebek, dsb)

    where_clause = " AND ".join(exists_clauses)
    query = f"""
        SELECT r.id_resep, r.judul
        FROM resep r
        WHERE {where_clause}
    """

    cursor.execute(query, params)
    results = cursor.fetchall()

    if results:
        resep_ids = [str(r["id_resep"]) for r in results]
        return resep_url([("ids", ",".join(resep_ids))])

    return resep_url([("cari_bahan", ",".join(bahan_list))])


# ---------------------
# Parser kombinasi kompleks: users, bahan, rating, kata khusus (terenak)
# ---------------------
def parse_combination_filters(msg):
    """
    Mengembalikan dict dengan kunci opsional:
      - users: list of usernames (strings)
      - bahan: list of bahan (strings)
      - min_rating: int
      - max_rating: int
      - sort: 'rating' (rating tertinggi)
    """
    out = {
        "users": [],
        "bahan": [],
        "min_rating": None,
        "max_rating": None,
        "sort": None,
    }

    text = msg.lower()

    # 1) Cari frasa user: "dari fikri dan athar", "dari fikri, athar"
    user_match = re.search(r"(?:dari|oleh|milik)\s+([a-z0-9_\-\s, dan&]+)", text)
    if user_match:
        raw = user_match.group(1)
        # split by 'dan', ',', '&'
        users = re.split(r"\s*(?:dan|,|&)\s*", raw)
        # DIUBAH: username = satu kata ("dari fikri11 yang cepat" → "fikri11")
        users = [u.split()[0] for u in users if u.strip()]
        out["users"] = [u for u in users if u not in KATA_BUKAN_BAHAN]

    # 2) Cari bahan: patterns after 'yang bahannya', 'yang bahannya ayam', 'pakai', 'punya'
    bahan_match = re.search(
        r"(?:yang\s+bahannya|yang\s+pakai|yang\s+menggunakan|pakai|punya|dengan)\s+([a-z0-9_\-\s, dan&]+)",
        text,
    )
    if bahan_match:
        raw_bahan = bahan_match.group(1)
        bahan_list = re.split(r"\s*(?:dan|,|&)\s*", raw_bahan)
        bahan_list = [b.strip() for b in bahan_list if b.strip()]
        out["bahan"] = bahan_list
    else:
        # fallback: cek ada kata 'ayam', 'telur' langsung disebutkan tanpa kata kunci
        # gunakan extract_ingredients_from_message sebagai fallback
        if any(
            k in text
            for k in ["ayam", "telur", "bawang", "tahu", "tempe", "daging", "ikan"]
        ):
            ext = extract_ingredients_from_message(text)
            if ext:
                out["bahan"] = ext

    # 3) Rating: "rating 4 ke atas", "rating minimal 3", "rating 3-5", "rating 4+"
    # pola range
    range_match = re.search(r"rating\s*(\d+)\s*[-–]\s*(\d+)", text)
    if range_match:
        out["min_rating"] = int(range_match.group(1))
        out["max_rating"] = int(range_match.group(2))
    else:
        # pola 'rating X ke atas' / 'rating minimal X' / 'rating X+'
        up_match = re.search(
            r"rating\s*(\d+)\s*(?:ke\s*atas|keatas|minimal|minimalnya|lebih\s*dari|>)|\brating\s*(\d+)\s*\+",
            text,
        )
        if up_match:
            # group may have None
            val = up_match.group(1) or up_match.group(2)
            if val:
                out["min_rating"] = int(val)
                out["max_rating"] = 5

        # pola 'rating di atas X' (strict greater than)
        above_match = re.search(r"rating\s*di\s*atas\s*(\d+)", text)
        if above_match:
            out["min_rating"] = int(above_match.group(1)) + 1
            out["max_rating"] = 5

    # 4) Kata kunci 'terenak' atau 'terbaik' -> prioritaskan rating tinggi
    if "terenak" in text or "terbaik" in text or "paling enak" in text:
        # set minimal rating 4 sebagai default jika belum ada rating
        if not out["min_rating"]:
            out["min_rating"] = 4
        out["sort"] = "rating"

    return out


# ---------------------
# Kata kunci (dicocokkan sebagai kata utuh lewat has_word)
# ---------------------
KATA_CEPAT = ["tercepat", "cepat", "kilat", "singkat", "praktis", "mudah", "gampang"]
KATA_LAMA = ["terlama", "lama"]
KATA_RATING_TINGGI = ["rating tinggi", "bintang tinggi", "terfavorit"]
KATEGORI_KEYWORDS = {
    "makanan ringan": "Makanan Ringan",
    "makanan berat": "Makanan Berat",
    "minuman": "Minuman",
    "snack": "Snack",
    "dessert": "Dessert",
}
LABEL_WAKTU = {
    "pagi": "sarapan pagi",
    "siang": "makan siang",
    "sore": "camilan sore",
    "malam": "makan malam",
    "larut": "larut malam",
}


def kumpulkan_filter(msg_lower):
    """
    Kumpulkan SEMUA filter yang disebut dalam satu kalimat, mis.
    "minuman yang cepat rating 4 ke atas" → kategori + waktu + rating sekaligus.
    Nama parameter sama dengan Search.vue sehingga pill filter di halaman ikut aktif.
    """
    params, pesan = [], []
    combo = parse_combination_filters(msg_lower)

    # Pembuat resep
    for u in combo["users"]:
        params.append(("user_resep[]", u))
    if combo["users"]:
        pesan.append(f"buatan {', '.join(combo['users'])}")

    # Bahan
    bahan = []
    for b in combo["bahan"]:
        bahan.extend(extract_ingredients_from_message(b))
    if not bahan and has_word(msg_lower, ["bahan", "menggunakan"]) and "rating" not in msg_lower:
        bahan = extract_ingredients_from_message(msg_lower)
    if bahan:
        params.append(("cari_bahan", ",".join(bahan)))
        pesan.append(f"bahan {', '.join(bahan)}")

    # Rating → dikirim sebagai rating[] supaya pill rating menyala
    if combo["min_rating"] is not None:
        max_r = combo["max_rating"] if combo["max_rating"] is not None else 5
        params += [("rating[]", r) for r in rating_range(combo["min_rating"], max_r)]
        pesan.append(f"rating {combo['min_rating']}–{max_r} ⭐")
    elif has_word(msg_lower, KATA_RATING_TINGGI):
        params += [("rating[]", r) for r in rating_range(3, 5)]
        combo["sort"] = combo["sort"] or "rating"
        pesan.append("rating tinggi 🌟")
    elif "rating terendah" in msg_lower:
        params += [("rating[]", r) for r in rating_range(0, 2)]
        pesan.append("rating terendah")

    if combo["sort"]:
        params.append(("sort", combo["sort"]))

    # Kategori (boleh lebih dari satu)
    for kw, ktg in KATEGORI_KEYWORDS.items():
        if kw in msg_lower:
            params.append(("ktg_masak[]", ktg))
            pesan.append(f"kategori {ktg}")

    # Waktu masak
    if has_word(msg_lower, KATA_CEPAT):
        params.append(("tgl_masak[]", "cepat"))
        pesan.append("waktu masak cepat (≤30 menit) ⚡")
        if has_word(msg_lower, ["tercepat"]) and not combo["sort"]:
            params.append(("sort", "tercepat"))   # DIUBAH: urutkan dari yang paling cepat
    elif has_word(msg_lower, KATA_LAMA):
        params.append(("tgl_masak[]", "lama"))
        pesan.append("waktu masak >30 menit ⏳")

    return params, pesan


KATA_REKOMENDASI = ["rekomendasi", "rekomendasikan", "saran", "sarankan", "makan apa", "dimakan", "masak apa"]
KATA_WAKTU_MAKAN = ["sarapan", "pagi", "siang", "sore", "malam", "larut", "tengah malam"]


def deteksi_waktu(msg_lower):
    """Waktu makan yang disebut; kalau tidak ada → sesuai jam sekarang."""
    if has_word(msg_lower, ["pagi", "sarapan"]):
        return "pagi"
    if has_word(msg_lower, ["siang"]):
        return "siang"
    if has_word(msg_lower, ["sore"]):
        return "sore"
    if has_word(msg_lower, ["larut", "tengah malam"]):
        return "larut"
    if has_word(msg_lower, ["malam"]):
        return "malam"
    return kode_waktu_sekarang()


def respon_rekomendasi(msg_lower):
    """
    Rekomendasi berbasis skor (sama dengan Beranda) + filter tambahan opsional:
      - kategori  : "rekomendasi minuman pagi"
      - waktu masak: "rekomendasi malam yang mudah/cepat"
    """
    waktu = deteksi_waktu(msg_lower)
    params = [("rekomendasi", waktu)]

    kategori = []
    for kw, ktg in KATEGORI_KEYWORDS.items():
        if kw in msg_lower:
            params.append(("ktg_masak[]", ktg))
            kategori.append(ktg.lower())

    durasi = ""
    if has_word(msg_lower, KATA_CEPAT):
        params.append(("tgl_masak[]", "cepat"))
        durasi = " yang cepat & mudah (≤30 menit) ⚡"
    elif has_word(msg_lower, KATA_LAMA):
        params.append(("tgl_masak[]", "lama"))
        durasi = " yang dimasak lebih lama (>30 menit)"

    jenis = " & ".join(kategori) if kategori else "resep"
    pesan = f"Berikut rekomendasi {jenis} untuk {LABEL_WAKTU[waktu]}{durasi} 🍳"
    return {"type": "redirect", "message": pesan, "url": resep_url(params)}


def jawab_intent(ints, intents_json):
    """Jawaban teks dari intents.json berdasarkan prediksi model NLP (None jika tidak ada)."""
    if ints:
        tag = ints[0]["intent"]
        for i in intents_json["intents"]:
            if i["tag"] == tag:
                return {"type": "text", "message": random.choice(i["responses"])}
    return None


# ---------------------
# Respon utama chatbot
# ---------------------
def get_response(ints, intents_json, user_message):
    msg_lower = user_message.lower().strip()

    # -----------------------------
    # 0a) Sapaan singkat ("selamat pagi", "halo") → jawab lewat intent, jangan dianggap filter
    # -----------------------------
    if re.match(r"^(selamat\s+(pagi|siang|sore|malam)|halo|hai|hi|hello|assalamualaikum)\b", msg_lower) \
            and len(msg_lower.split()) <= 3:
        jawab = jawab_intent(ints, intents_json)
        return jawab or {"type": "text", "message": "Halo! Mau masak apa hari ini? 🍳"}

    # -----------------------------
    # 0b) Pertanyaan cara pakai / bantuan → jangan dianggap filter
    #     ("cara pakai deteksi bahan" sebelumnya terbaca sebagai bahan "deteksi")
    # -----------------------------
    if has_word(msg_lower, ["cara", "bagaimana", "gimana", "bantuan", "fitur", "tutorial"]):
        if has_word(msg_lower, ["foto", "gambar", "deteksi", "kamera", "scan"]):
            return {
                "type": "text",
                "message": "Tekan tombol Galeri atau Kamera di bawah, pilih foto bahan (boleh beberapa sekaligus), "
                           "lalu tekan \"Kirim foto\". Aku akan mengenali bahannya — kamu bisa hapus yang keliru, "
                           "lalu tekan \"Cari resep\". 📷",
            }
        jawab = jawab_intent(ints, intents_json)
        if jawab:
            return jawab

    # -----------------------------
    # 1) Rekomendasi eksplisit ("rekomendasi malam yang mudah", "rekomendasi dong")
    #    DIUBAH: dicek lebih dulu, dan boleh digabung kategori + waktu masak
    # -----------------------------
    if has_word(msg_lower, KATA_REKOMENDASI):
        return respon_rekomendasi(msg_lower)

    # -----------------------------
    # 2) Filter (pembuat, bahan, rating, kategori, waktu masak) — bisa dikombinasikan
    # -----------------------------
    params, pesan = kumpulkan_filter(msg_lower)
    if params:
        return {
            "type": "redirect",
            "message": "Menampilkan resep: " + " · ".join(pesan),
            "url": resep_url(params),
        }

    # -----------------------------
    # 3) Hanya menyebut waktu makan ("resep sarapan", "makan malam apa")
    # -----------------------------
    if has_word(msg_lower, KATA_WAKTU_MAKAN):
        return respon_rekomendasi(msg_lower)

    # -----------------------------
    # 4) Nama resep spesifik
    # -----------------------------
    resep_match = re.search(r"(?:aku mau resep|punya resep|resep buatan|resep)\s+(.+)", msg_lower)
    if resep_match:
        nama_resep = resep_match.group(1).strip()
        return {
            "type": "redirect",
            "message": f"Menampilkan resep '{nama_resep}'...",
            "url": resep_url([("cari_resep", nama_resep)]),
        }

    # -----------------------------
    # 5) NLP fallback (intents.json)
    # -----------------------------
    jawab = jawab_intent(ints, intents_json)
    if jawab:
        return jawab

    # Default
    return {"type": "text", "message": "Maaf, saya tidak mengerti maksud Anda."}



# ---------------------
# Endpoint utama
# ---------------------
@app.route("/chat", methods=["POST"])
def chat():
    user_message = request.json.get("message", "")
    intents_pred = predict_class(user_message)
    response_data = get_response(intents_pred, intents, user_message)
    return jsonify(response_data)

# -------------------
# Endpoint prediksi gambar
# -------------------
@app.route("/predict_image", methods=["POST"])
def predict_image_endpoint():
    if 'file' not in request.files:
        return jsonify({"status": "error", "message": "Tidak ada file yang dikirim"}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"status": "error", "message": "Nama file kosong"}), 400

    # Simpan sementara
    os.makedirs("temp", exist_ok=True)
    temp_path = os.path.join("temp", file.filename)
    file.save(temp_path)

    # Prediksi
    result = predict_food_image(temp_path)
    os.remove(temp_path)

    if "error" in result:
        return jsonify({"status": "error", "message": result["error"]}), 500

    return jsonify({"status": "success", "data": result})




if __name__ == "__main__":
    print("🚀 Chatbot server running on port 5000...")
    app.run(port=5000, debug=False)