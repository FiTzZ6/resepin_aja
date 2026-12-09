<script setup>
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { Link, usePage, router } from '@inertiajs/vue3'
import { motion, AnimatePresence } from 'motion-v'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import StarRating from './components/StarRating.vue';
import SaveButton from './components/SaveButton.vue';
import ScrollWords from './components/ScrollWords.vue';
import App from './App.vue';
import { cardIn, cardHover, cardHoverSoft, ease, staggerDelay } from './composables/motionPresets'

document.title = "Detail Resep – Resepin Aja";
const data = defineProps({ resepDetail: Array })
const userData = usePage().props.auth_user;

const dataRating = ref([])
const rating = ref(0)
const comment = ref('')
const existingRating = ref(null)
const isLoading = ref(false)
const isFetching = ref(false)
const activeTab = ref('bahan')
const checkedSteps = ref(new Set())

onMounted(async () => {
  isFetching.value = true
  await fetchAllRating()
})

const fetchAllRating = async () => {
  try {
    if (userData) await fetchUserRating()
    const res = await fetch(`/api/ratingresep/${data.resepDetail["resep"].id_resep}`)
    const json = await res.json()
    dataRating.value = json.data || []
  } catch (e) { console.error(e) }
  finally {
    isFetching.value = false
    await nextTick()
    refreshScroll()
  }
}

// ── Animasi ──
const refreshScroll = (delay = 0) => setTimeout(() => ScrollTrigger.refresh(), delay)

// Tinggi tab berubah saat ganti tab → hitung ulang setelah animasi keluar/masuk selesai
watch(activeTab, () => refreshScroll(450))

const tabPanel = {
  initial: { opacity: 0, y: 14 },
  animate: { opacity: 1, y: 0, transition: { duration: 0.35, ease } },
  exit: { opacity: 0, y: -10, transition: { duration: 0.2 } },
}

const rowIn = (i) => ({
  initial: { opacity: 0, x: -16 },
  animate: { opacity: 1, x: 0, transition: { duration: 0.45, ease, delay: 0.05 + staggerDelay(i, 0.04, 12) } },
})

const progress = computed(() => {
  const total = data.resepDetail['langkah']?.length || 0
  return total ? Math.round(checkedSteps.value.size / total * 100) : 0
})

const fetchUserRating = async () => {
  try {
    const res = await fetch(`/api/user-rating/${data.resepDetail["resep"].id_resep}/${data.resepDetail["resep"].id_user}`)
    const d = await res.json()
    if (d.exists && d.rating) {
      existingRating.value = d.rating
      rating.value = d.rating.bintang
      comment.value = d.rating.komentar || ''
    } else { existingRating.value = null; rating.value = 0; comment.value = '' }
  } catch (e) { console.error(e) }
}

const submitRating = async () => {
  isLoading.value = true
  try {
    const res = await fetch('/api/submit-rating', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-TOKEN': document.querySelector('meta[name="csrf-token"]').content },
      body: JSON.stringify({ id_resep: data.resepDetail["resep"].id_resep, id_user: data.resepDetail["resep"].id_user, bintang: rating.value, komentar: comment.value })
    })
    const d = await res.json()
    if (d.success) { await fetchAllRating(); await fetchUserRating() }
  } catch (e) { console.error(e) }
  finally { isLoading.value = false }
}

const deleteRating = async () => {
  if (!confirm('Hapus ulasan?')) return
  isLoading.value = true
  try {
    const res = await fetch('/api/del-rating', {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-TOKEN': document.querySelector('meta[name="csrf-token"]').content },
      body: JSON.stringify({ id_resep: data.resepDetail["resep"].id_resep, id_user: data.resepDetail["resep"].id_user })
    })
    const d = await res.json()
    if (d.success) { existingRating.value = null; rating.value = 0; comment.value = ''; await fetchAllRating() }
  } catch (e) { console.error(e) }
  finally { isLoading.value = false }
}

const deleteResep = async (id_resep) => {
  if (!confirm('Hapus resep ini?')) return
  try {
    const res = await fetch('/api/deleteresep', {
      method: 'DELETE',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-TOKEN': document.querySelector('meta[name="csrf-token"]').content },
      body: JSON.stringify({ id_resep })
    })
    const d = await res.json()
    if (!res.ok) throw new Error(d.message || 'Gagal')
    alert(d.message); router.visit('/')
  } catch (e) { alert(e.message); console.error(e) }
}

const toggleStep = (id) => {
  const s = new Set(checkedSteps.value)
  s.has(id) ? s.delete(id) : s.add(id)
  checkedSteps.value = s
}
</script>

<template>
  <App>

    <!-- ═══ HERO ═══ -->
    <section class="hero">
      <div class="hero-bg"
        :style="`background-image:url('http://localhost:8000/storage/${resepDetail['resep'].gambar}')`">
      </div>
      <div class="hero-overlay"></div>

      <div class="hero-body">
        <!-- Gambar resep -->
        <motion.div
          class="hero-img-wrap"
          :initial="{ opacity: 0, y: 40, rotate: -3, scale: 0.94 }"
          :animate="{ opacity: 1, y: 0, rotate: 0, scale: 1 }"
          :transition="{ duration: 0.9, ease }"
          :whileHover="{ scale: 1.03, rotate: 1.5, transition: { type: 'spring', stiffness: 260, damping: 18 } }"
        >
          <img
            :src="`http://localhost:8000/storage/${resepDetail['resep'].gambar}`"
            :alt="resepDetail['resep'].judul"
            class="hero-img"
          />
        </motion.div>

        <!-- Info -->
        <div class="hero-info">
          <span class="badge-unggulan">
            <i class="bi bi-award-fill"></i> Resep Unggulan
          </span>

          <ScrollWords tag="h1" class="hero-title" :text="resepDetail['resep'].judul" :stagger="0.06" start="top 98%" />

          <div class="hero-author">
            <i class="bi bi-person-circle"></i>
            Oleh&nbsp;
            <Link :href="`/profil/${resepDetail['resep'].id_user}`" class="author-link">
              {{ resepDetail['resep'].username }}
            </Link>
          </div>

          <div class="hero-chips">
            <span class="chip"><i class="bi bi-fork-knife"></i> {{ resepDetail['resep'].ktg_masak }}</span>
            <span class="chip"><i class="bi bi-clock"></i> {{ resepDetail['resep'].wkt_masak }} Menit</span>
            <span class="chip"><i class="bi bi-people-fill"></i> {{ resepDetail['resep'].prs_masak }} Porsi</span>
            <span class="chip"><i class="bi bi-egg-fried"></i> {{ resepDetail['resep'].jumlah_bahan }} Bahan</span>
          </div>

          <div class="hero-rating">
            <StarRating :rating="resepDetail['resep'].bintang" />
            <span class="rating-num">{{ resepDetail['resep'].bintang || '0' }}</span>
            <span class="rating-count">({{ resepDetail['resep'].jml_bintang }} ulasan)</span>
          </div>

          <div class="hero-actions">
            <SaveButton :resepData="resepDetail['resep']" class="btn-save" />
            <button class="btn-icon" onclick="window.print()" title="Cetak">
              <i class="bi bi-printer"></i>
            </button>
            <template v-if="userData && resepDetail['resep'].id_user == userData.id_user">
              <Link :href="`/editresep/${resepDetail['resep'].id_resep}`" class="btn-icon" title="Edit">
                <i class="bi bi-pencil"></i>
              </Link>
              <button @click="deleteResep(resepDetail['resep'].id_resep)" class="btn-icon btn-icon--danger" title="Hapus">
                <i class="bi bi-trash"></i>
              </button>
            </template>
          </div>
        </div>
      </div>
    </section>

    <!-- ═══ BODY ═══ -->
    <div class="page-body">
      <div class="body-layout">

        <!-- ── KIRI ── -->
        <div class="col-left">

          <!-- Deskripsi -->
          <motion.div class="desc-card" v-bind="cardIn()" :whileHover="cardHoverSoft">
            <i class="bi bi-quote desc-icon"></i>
            <p class="desc-text">"{{ resepDetail['resep'].deskripsi }}"</p>
          </motion.div>

          <!-- Quick stats (mobile) -->
          <motion.div class="quick-stats" v-bind="cardIn(0.05)">
            <div class="qs-col">
              <i class="bi bi-clock qs-icon"></i>
              <span class="qs-val">{{ resepDetail['resep'].wkt_masak }}</span>
              <span class="qs-lbl">Menit</span>
            </div>
            <div class="qs-sep"></div>
            <div class="qs-col">
              <i class="bi bi-people qs-icon"></i>
              <span class="qs-val">{{ resepDetail['resep'].prs_masak }}</span>
              <span class="qs-lbl">Porsi</span>
            </div>
            <div class="qs-sep"></div>
            <div class="qs-col">
              <i class="bi bi-egg-fried qs-icon"></i>
              <span class="qs-val">{{ resepDetail['resep'].jumlah_bahan }}</span>
              <span class="qs-lbl">Bahan</span>
            </div>
          </motion.div>

          <!-- TABS -->
          <motion.div class="tab-block" v-bind="cardIn(0.1)">
            <div class="tab-nav">
              <button class="tab-btn" :class="{ active: activeTab==='bahan' }" @click="activeTab='bahan'">
                <i class="bi bi-basket2-fill"></i> Bahan
              </button>
              <button class="tab-btn" :class="{ active: activeTab==='alat' }" @click="activeTab='alat'">
                <i class="bi bi-tools"></i> Alat
              </button>
              <button class="tab-btn" :class="{ active: activeTab==='cara' }" @click="activeTab='cara'">
                <i class="bi bi-fire"></i> Cara Masak
              </button>
            </div>

            <div class="tab-body">
              <AnimatePresence mode="wait">

                <!-- Bahan -->
                <motion.div v-if="activeTab==='bahan'" key="bahan" v-bind="tabPanel">
                  <ScrollWords tag="h3" class="tab-title" text="Bahan-Bahan"><i class="bi bi-basket2-fill"></i></ScrollWords>
                  <div class="list-items">
                    <motion.div
                      class="list-row"
                      v-for="(b,i) in resepDetail['bahan']" :key="b.id_bahan"
                      v-bind="rowIn(i)"
                      :whileHover="{ x: 6 }"
                    >
                      <span class="row-num">{{ i+1 }}</span>
                      <span class="row-name">{{ b.nama_bahan }}</span>
                      <span class="row-amount">{{ b.jml_bahan }} {{ b.stn_bahan }}</span>
                    </motion.div>
                  </div>
                </motion.div>

                <!-- Alat -->
                <motion.div v-else-if="activeTab==='alat'" key="alat" v-bind="tabPanel">
                  <ScrollWords tag="h3" class="tab-title" text="Alat-Alat"><i class="bi bi-tools"></i></ScrollWords>
                  <div class="list-items">
                    <motion.div
                      class="list-row"
                      v-for="(a,i) in resepDetail['alat']" :key="a.id_alat"
                      v-bind="rowIn(i)"
                      :whileHover="{ x: 6 }"
                    >
                      <span class="row-num">{{ i+1 }}</span>
                      <span class="row-name">{{ a.nama_alat }}</span>
                    </motion.div>
                  </div>
                </motion.div>

                <!-- Cara Masak -->
                <motion.div v-else key="cara" v-bind="tabPanel">
                  <ScrollWords tag="h3" class="tab-title" text="Cara Memasak"><i class="bi bi-fire"></i></ScrollWords>
                  <div class="steps-list">
                    <motion.div
                      v-for="(l,i) in resepDetail['langkah']" :key="l.id_langkah"
                      class="step-row"
                      :class="{ 'step-done': checkedSteps.has(l.id_langkah) }"
                      v-bind="rowIn(i)"
                      :whileHover="{ x: 6 }"
                      :whilePress="{ scale: 0.99 }"
                      @click="toggleStep(l.id_langkah)"
                    >
                      <div class="step-num">
                        <i v-if="checkedSteps.has(l.id_langkah)" class="bi bi-check-lg"></i>
                        <span v-else>{{ l.urutan }}</span>
                      </div>
                      <p class="step-text">{{ l.cara_langkah }}</p>
                    </motion.div>
                  </div>
                  <p class="step-hint"><i class="bi bi-hand-index"></i> Ketuk langkah untuk menandai selesai</p>
                </motion.div>

              </AnimatePresence>
            </div>
          </motion.div>

          <!-- Rating form -->
          <motion.div class="section-card" v-if="userData" v-bind="cardIn()">
            <ScrollWords tag="h3" class="card-title" text="Berikan Ulasanmu"><i class="bi bi-pencil-square"></i></ScrollWords>
            <div class="star-row">
              <i
                v-for="s in 5" :key="s"
                class="bi bi-star-fill star-btn"
                :class="{ 'star-on': s <= rating }"
                :style="existingRating ? 'pointer-events:none' : ''"
                @click="rating = s"
              ></i>
            </div>
            <p class="star-label">{{ rating }}/5</p>
            <textarea
              v-model="comment" rows="4" class="field-textarea"
              placeholder="Bagikan pengalamanmu memasak resep ini..."
              :disabled="!!existingRating"
            ></textarea>
            <div style="display:flex;gap:10px">
              <button v-if="!existingRating" @click="submitRating" class="btn-gold" :disabled="isLoading || rating===0">
                <span v-if="!isLoading"><i class="bi bi-send-fill"></i> Kirim Ulasan</span>
                <span v-else class="spinner-border spinner-border-sm"></span>
              </button>
              <button v-else @click="deleteRating" class="btn-danger" :disabled="isLoading">
                <span v-if="!isLoading"><i class="bi bi-trash-fill"></i> Hapus Ulasan</span>
                <span v-else class="spinner-border spinner-border-sm"></span>
              </button>
            </div>
          </motion.div>

          <!-- Reviews -->
          <motion.div class="section-card" v-bind="cardIn()">
            <ScrollWords tag="h3" class="card-title" :text="`Ulasan (${dataRating.length})`"><i class="bi bi-chat-square-text"></i></ScrollWords>
            <div v-if="dataRating.length" class="reviews-list">
              <motion.div
                class="review-item"
                v-for="(r, i) in dataRating" :key="r.id_rating"
                v-bind="cardIn(staggerDelay(i), 24)"
                :whileHover="cardHover"
              >
                <div class="review-top">
                  <div class="review-user">
                    <div class="review-ava">{{ r.username?.charAt(0)?.toUpperCase() }}</div>
                    <Link :href="`/profil/${r.id_user}`" class="review-uname">{{ r.username }}</Link>
                  </div>
                  <StarRating :rating="r.bintang" />
                </div>
                <p class="review-text">{{ r.komentar }}</p>
              </motion.div>
            </div>
            <div v-else class="reviews-empty">
              <i class="bi bi-chat-dots"></i>
              <p>Belum ada ulasan. Jadilah yang pertama!</p>
            </div>
          </motion.div>

        </div>

        <!-- ── SIDEBAR ── -->
        <aside class="col-sidebar">

          <motion.div class="widget" v-bind="cardIn(0.1)" :whileHover="cardHoverSoft">
            <ScrollWords tag="h4" class="widget-title" text="Info Resep"><i class="bi bi-info-circle-fill"></i></ScrollWords>
            <div class="widget-grid">
              <motion.div class="wstat" :whileHover="{ y: -4, scale: 1.04 }">
                <i class="bi bi-clock wstat-icon"></i>
                <span class="wstat-val">{{ resepDetail['resep'].wkt_masak }}</span>
                <span class="wstat-lbl">Menit</span>
              </motion.div>
              <motion.div class="wstat" :whileHover="{ y: -4, scale: 1.04 }">
                <i class="bi bi-people-fill wstat-icon"></i>
                <span class="wstat-val">{{ resepDetail['resep'].prs_masak }}</span>
                <span class="wstat-lbl">Porsi</span>
              </motion.div>
              <motion.div class="wstat" :whileHover="{ y: -4, scale: 1.04 }">
                <i class="bi bi-egg-fried wstat-icon"></i>
                <span class="wstat-val">{{ resepDetail['resep'].jumlah_bahan }}</span>
                <span class="wstat-lbl">Bahan</span>
              </motion.div>
              <motion.div class="wstat" :whileHover="{ y: -4, scale: 1.04 }">
                <i class="bi bi-star-fill wstat-icon wstat-gold"></i>
                <span class="wstat-val">{{ resepDetail['resep'].bintang || '–' }}</span>
                <span class="wstat-lbl">Rating</span>
              </motion.div>
            </div>
          </motion.div>

          <motion.div class="widget" v-if="resepDetail['langkah']?.length" v-bind="cardIn(0.18)" :whileHover="cardHoverSoft">
            <ScrollWords tag="h4" class="widget-title" text="Progress Memasak"><i class="bi bi-check2-all"></i></ScrollWords>
            <div class="progress-track">
              <motion.div
                class="progress-fill"
                :initial="{ width: '0%' }"
                :animate="{ width: `${progress}%` }"
                :transition="{ duration: 0.5, ease }"
              ></motion.div>
            </div>
            <p class="progress-lbl">{{ checkedSteps.size }}/{{ resepDetail['langkah'].length }} langkah selesai</p>
          </motion.div>

          <motion.div class="widget" v-bind="cardIn(0.26)" :whileHover="cardHoverSoft">
            <ScrollWords tag="h4" class="widget-title" text="Kategori"><i class="bi bi-tag-fill"></i></ScrollWords>
            <span class="kat-pill">{{ resepDetail['resep'].ktg_masak }}</span>
          </motion.div>

        </aside>

      </div>
    </div>

  </App>
</template>

<style scoped>
/* Semua warna memakai variabel tema dari App.vue (dark / light) */

/* HERO — selalu gelap karena teks di atas foto berwarna putih */
.hero {
  position: relative; min-height: 70vh;
  display: flex; align-items: flex-end;
  overflow: hidden; width: 100%;
  background: #0b0b0b;
}
.hero-bg {
  position: absolute; inset: 0;
  background-size: cover; background-position: center;
  filter: blur(3px) brightness(0.32) grayscale(1);
  transform: scale(1.06);
}
.hero-overlay {
  position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(9,9,9,.10) 0%, rgba(9,9,9,.70) 50%, rgba(9,9,9,.97) 100%);
}
.hero-body {
  position: relative; z-index: 2; width: 100%;
  padding: 120px 48px 52px;
  display: flex; gap: 40px; align-items: flex-end;
}
.hero-img-wrap { flex-shrink: 0; }
.hero-img {
  width: 260px; height: 340px; object-fit: cover;
  border-radius: 18px; border: 2px solid rgba(255,255,255,.22);
  box-shadow: 0 24px 64px rgba(0,0,0,.45);
}
.hero-info { flex: 1; display: flex; flex-direction: column; gap: 14px; }
.badge-unggulan {
  display: inline-flex; align-items: center; gap: 6px; width: fit-content;
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: .08em;
  padding: 5px 14px; border-radius: 50px;
  background: rgba(255,255,255,.13); color: #f2f2f2;
  border: 1px solid rgba(255,255,255,.28);
}
.hero-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(2rem, 3.5vw, 3.4rem);
  font-weight: 900; color: #fff; margin: 0; line-height: 1.12;
}
.hero-author { font-size: 14px; color: rgba(255,255,255,.72); display: flex; align-items: center; gap: 7px; }
.author-link { color: #fff; font-weight: 700; transition: color .15s; }
.author-link:hover { color: #d8d8d8; }
.hero-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 500; color: rgba(255,255,255,.88);
  background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.20);
  padding: 6px 14px; border-radius: 50px;
}
.chip i { color: #fff; font-size: 13px; }
.hero-rating { display: flex; align-items: center; gap: 9px; }
.rating-num { font-size: 14px; font-weight: 700; color: #fff; }
.rating-count { font-size: 13px; color: rgba(255,255,255,.58); }
.hero-actions { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.btn-save {
  display: inline-flex; align-items: center; gap: 8px;
  font-size: 14px; font-weight: 600; background: #f2f2f2; color: #111;
  border: 1px solid #fff; padding: 11px 24px; border-radius: 50px;
  cursor: pointer; text-decoration: none; transition: all .18s;
}
.btn-save:hover { background: #fff; transform: translateY(-1px); color: #000; }
.btn-icon {
  width: 44px; height: 44px; border-radius: 50%;
  background: rgba(255,255,255,.12); border: 1px solid rgba(255,255,255,.22);
  color: rgba(255,255,255,.88); font-size: 17px; cursor: pointer;
  display: flex; align-items: center; justify-content: center;
  text-decoration: none; transition: all .15s;
}
.btn-icon:hover { background: rgba(255,255,255,.24); color: #fff; }
.btn-icon--danger:hover { background: rgba(255,255,255,.32); color: #fff; border-color: rgba(255,255,255,.5); }

/* BODY */
.page-body { padding: 40px 48px 80px; background: var(--bg); }
.body-layout { display: grid; grid-template-columns: 1fr 300px; gap: 32px; align-items: start; }
.col-left { display: flex; flex-direction: column; gap: 24px; }
.desc-card {
  position: relative; background: var(--bg2); border: 1px solid var(--border);
  border-left: 4px solid var(--gold); border-radius: 0 14px 14px 0; padding: 22px 24px;
}
.desc-icon { position: absolute; top: -8px; left: 16px; font-size: 28px; color: var(--text3); }
.desc-text {
  font-family: 'Playfair Display', serif; font-style: italic;
  font-size: 16px; color: var(--text2); line-height: 1.8; margin: 0;
}

/* QUICK STATS */
.quick-stats {
  display: none; background: var(--bg2); border: 1px solid var(--border);
  border-radius: 14px; padding: 20px 24px; align-items: center; justify-content: space-around;
}
.qs-col { text-align: center; }
.qs-icon { font-size: 22px; color: var(--text3); display: block; margin-bottom: 6px; }
.qs-val { display: block; font-size: 22px; font-weight: 700; color: var(--text); line-height: 1; }
.qs-lbl { font-size: 11px; color: var(--text3); margin-top: 3px; display: block; }
.qs-sep { width: 1px; height: 40px; background: var(--border2); }

/* TABS */
.tab-block { background: var(--bg2); border: 1px solid var(--border); border-radius: 18px; overflow: hidden; }
.tab-nav { display: flex; background: var(--bg3); border-bottom: 1px solid var(--border); padding: 6px; gap: 4px; }
.tab-btn {
  flex: 1; display: flex; align-items: center; justify-content: center; gap: 8px;
  font-size: 13px; font-weight: 600; padding: 11px 16px; border-radius: 10px;
  background: transparent; border: none; color: var(--text3); cursor: pointer; transition: all .18s;
}
.tab-btn:hover { color: var(--text); background: var(--bg4); }
.tab-btn.active { color: var(--accent-text); background: var(--gold); box-shadow: var(--shadow); }
.tab-body { padding: 28px; }
.tab-title {
  font-family: 'Playfair Display', serif; font-size: 1.35rem; font-weight: 700;
  color: var(--text); margin: 0 0 18px; display: flex; align-items: center; gap: 10px;
}
.tab-title i { color: var(--text2); }

/* BAHAN & ALAT */
.list-items { display: flex; flex-direction: column; gap: 8px; }
.list-row {
  display: flex; align-items: center; gap: 14px; padding: 13px 16px;
  background: var(--bg3); border: 1px solid var(--border); border-radius: 12px; transition: background .15s, border-color .15s;
}
.list-row:hover { background: var(--bg4); border-color: var(--border2); }
.row-num {
  width: 32px; height: 32px; border-radius: 50%; flex-shrink: 0;
  background: var(--gold-bg); color: var(--text); border: 1px solid var(--gold-bd);
  display: flex; align-items: center; justify-content: center; font-size: 12px; font-weight: 700;
}
.row-name { flex: 1; font-size: 14px; font-weight: 600; color: var(--text); }
.row-amount {
  font-size: 12px; font-weight: 700; color: var(--text); background: var(--bg4);
  border: 1px solid var(--border2); padding: 4px 12px; border-radius: 50px; white-space: nowrap;
}

/* LANGKAH */
.steps-list { display: flex; flex-direction: column; gap: 10px; }
.step-row {
  display: flex; gap: 16px; padding: 18px 16px; background: var(--bg3);
  border: 1px solid var(--border); border-left: 3px solid var(--border2);
  border-radius: 0 12px 12px 0; cursor: pointer; transition: background .2s, border-color .2s;
}
.step-row:hover { background: var(--bg4); }
.step-done { border-left-color: var(--gold) !important; }
.step-done .step-text { opacity: .55; }
.step-num {
  width: 40px; height: 40px; border-radius: 10px; flex-shrink: 0;
  background: var(--gold-bg); color: var(--text); border: 1px solid var(--gold-bd);
  display: flex; align-items: center; justify-content: center;
  font-family: 'Playfair Display', serif; font-size: 17px; font-weight: 700;
}
.step-done .step-num { background: var(--gold); color: var(--accent-text); border-color: var(--gold); }
.step-text { flex: 1; font-size: 14px; line-height: 1.75; color: var(--text2); margin: 0; padding-top: 4px; transition: opacity .2s; }
.step-hint { font-size: 12px; color: var(--text3); text-align: center; margin: 10px 0 0; }

/* FORM & ULASAN */
.section-card {
  background: var(--bg2); border: 1px solid var(--border); border-radius: 18px; padding: 24px;
  display: flex; flex-direction: column; gap: 16px;
}
.card-title {
  font-family: 'Playfair Display', serif; font-size: 1.2rem; font-weight: 700;
  color: var(--text); margin: 0; display: flex; align-items: center; gap: 9px;
}
.card-title i { color: var(--text2); }
.star-row { display: flex; gap: 8px; }
.star-btn { font-size: 26px; color: var(--text4); cursor: pointer; transition: color .15s, transform .15s; }
.star-btn:hover { color: var(--text2); }
.star-on { color: var(--gold); transform: scale(1.1); }
.star-label { font-size: 13px; font-weight: 700; color: var(--text); margin: 0; }
.field-textarea {
  width: 100%; box-sizing: border-box; background: var(--bg3); border: 1px solid var(--border);
  border-radius: 12px; padding: 13px 15px; font-size: 14px; color: var(--text);
  resize: vertical; min-height: 100px; outline: none; font-family: 'Outfit', sans-serif; transition: border-color .15s, background .15s;
}
.field-textarea:focus { border-color: var(--gold); background: var(--bg2); box-shadow: 0 0 0 3px var(--gold-bg); }
.field-textarea::placeholder { color: var(--text4); }
.field-textarea:disabled { opacity: .6; cursor: not-allowed; }
.btn-gold {
  display: inline-flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600;
  background: var(--gold); color: var(--accent-text); border: 1px solid var(--gold); padding: 11px 22px;
  border-radius: 50px; cursor: pointer; transition: all .18s;
}
.btn-gold:hover { background: var(--gold-light); border-color: var(--gold-light); }
.btn-gold:disabled { opacity: .4; cursor: not-allowed; }
.btn-danger {
  display: inline-flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600;
  background: var(--danger-bg); color: var(--text); border: 1px solid var(--border2); padding: 11px 22px;
  border-radius: 50px; cursor: pointer; transition: all .18s;
}
.btn-danger:hover { background: var(--bg4); color: var(--text); border-color: var(--border2); }
.btn-danger:disabled { opacity: .4; cursor: not-allowed; }
.reviews-list { display: flex; flex-direction: column; gap: 12px; }
.review-item { background: var(--bg3); border: 1px solid var(--border); border-radius: 12px; padding: 16px; transition: background .15s, border-color .15s; }
.review-item:hover { background: var(--bg4); border-color: var(--border2); }
.review-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.review-user { display: flex; align-items: center; gap: 10px; }
.review-ava {
  width: 34px; height: 34px; border-radius: 50%; background: var(--gold-bg);
  border: 1.5px solid var(--gold-bd); color: var(--text); font-size: 13px; font-weight: 700;
  display: flex; align-items: center; justify-content: center;
}
.review-uname { font-size: 13px; font-weight: 700; color: var(--text); text-decoration: none; }
.review-uname:hover { color: var(--text2); }
.review-text { font-size: 13px; color: var(--text2); line-height: 1.65; margin: 0; }
.reviews-empty { text-align: center; padding: 28px; color: var(--text3); }
.reviews-empty i { font-size: 38px; display: block; margin-bottom: 10px; color: var(--text4); }
.reviews-empty p { font-size: 13px; }

/* SIDEBAR */
.col-sidebar { position: sticky; top: 82px; display: flex; flex-direction: column; gap: 16px; }
.widget { background: var(--bg2); border: 1px solid var(--border); border-radius: 16px; padding: 20px; }
.widget-title {
  font-family: 'Playfair Display', serif; font-size: 1.05rem; font-weight: 700;
  color: var(--text); margin: 0 0 16px; display: flex; align-items: center; gap: 8px;
}
.widget-title i { color: var(--text2); }
.widget-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.wstat {
  display: flex; flex-direction: column; align-items: center; text-align: center;
  padding: 14px 10px; background: var(--bg3); border-radius: 12px; border: 1px solid var(--border);
}
.wstat-icon { font-size: 20px; color: var(--text3); margin-bottom: 7px; }
.wstat-gold { color: var(--gold) !important; }
.wstat-val { font-size: 20px; font-weight: 700; color: var(--text); line-height: 1; }
.wstat-lbl { font-size: 11px; color: var(--text3); margin-top: 3px; }
.progress-track { height: 7px; background: var(--bg4); border-radius: 7px; overflow: hidden; margin-bottom: 8px; }
.progress-fill { height: 100%; background: linear-gradient(90deg, var(--gold), var(--text3)); border-radius: 7px; min-width: 4px; }
.progress-lbl { font-size: 12px; color: var(--text3); text-align: center; margin: 0; }
.kat-pill {
  display: inline-flex; font-size: 13px; font-weight: 700;
  background: var(--gold-bg); color: var(--text); border: 1px solid var(--gold-bd);
  padding: 7px 16px; border-radius: 50px;
}

/* RESPONSIVE */
@media (max-width: 1024px) {
  .body-layout { grid-template-columns: 1fr; }
  .col-sidebar { position: static; }
  .quick-stats { display: flex; }
  .widget-grid { grid-template-columns: repeat(4, 1fr); }
}
@media (max-width: 768px) {
  .hero-body { flex-direction: column; align-items: center; text-align: center; padding: 100px 20px 40px; gap: 24px; }
  .hero-img { width: 200px; height: 260px; }
  .hero-chips, .hero-rating, .hero-actions { justify-content: center; }
  .hero-author { justify-content: center; }
  .hero-title { font-size: 2rem; }
  .page-body { padding: 32px 20px 60px; }
  .tab-body { padding: 18px; }
  .tab-btn { font-size: 12px; padding: 10px 8px; }
  .tab-btn i { display: none; }
  .widget-grid { grid-template-columns: 1fr 1fr; }
}
@media (max-width: 480px) {
  .page-body { padding: 24px 16px 60px; }
  .list-row { gap: 9px; padding: 11px; }
  .row-name { font-size: 13px; }
  .row-amount { font-size: 11px; padding: 4px 8px; }
  .review-top { align-items: flex-start; gap: 8px; flex-wrap: wrap; }
}
@media print {
  .hero { min-height: auto; }
  .hero-body { padding: 24px; }
  .hero-bg, .hero-overlay, .hero-actions, .col-sidebar { display: none !important; }
  .page-body { padding: 20px; background: #fff; }
  .tab-block, .section-card, .desc-card, .widget { break-inside: avoid; }
}
</style>
