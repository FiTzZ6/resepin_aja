<script setup>
import { Head, Link } from '@inertiajs/vue3'
import App from './App.vue'
import ResepCard from './components/ResepCard.vue'
import { ref, computed, watch, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

// Persistent layout: App (navbar, chatbot, Lenis) tidak dibuat ulang tiap pindah halaman
defineOptions({ layout: App })

const props = defineProps({
  resepbest: { type: Array, default: () => [] },
  resepbaru: { type: Array, default: () => [] },
  // Opsional dari controller: { total_resep, total_pengguna, total_bahan }
  stats: { type: Object, default: null },
})

/* ════════════════════════════════
   UTIL
════════════════════════════════ */
// Path relatif → tetap jalan setelah deploy (bukan localhost:8000)
const storageUrl = (path) => (path ? `/storage/${path}` : '')

/* ════════════════════════════════
   REKOMENDASI WAKTU
════════════════════════════════ */
const waktuSekarang = ref('')
const kategoriWaktu = ref('')
const durasiIdeal = ref('')
const deskripsiWaktu = ref('')
const kategoriPrioritas = ref([])
const jamRange = ref('')
const isFallback = ref(false)
const loadingRekom = ref(true)
const rekomError = ref(false)
const resepRekomendasi = ref([])
let rekomTimer = null

const fetchRekomendasi = async ({ silent = false } = {}) => {
  if (!silent) { loadingRekom.value = true; rekomError.value = false }
  try {
    const { data } = await axios.get('/rekomendasi-waktu')
    waktuSekarang.value = data.jam

    // Masih di slot waktu yang sama → cukup update jam, grid tidak diganti (tidak loncat)
    if (silent && data.waktu === kategoriWaktu.value) return

    resepRekomendasi.value = data.data || []
    kategoriWaktu.value = data.waktu
    durasiIdeal.value = data.durasi_ideal
    deskripsiWaktu.value = data.deskripsi
    kategoriPrioritas.value = data.kategori || []
    jamRange.value = data.jam_range || ''
    isFallback.value = !!data.fallback
  } catch (e) {
    console.error(e)
    if (!silent) rekomError.value = true
  } finally {
    loadingRekom.value = false
  }
}

/* ════════════════════════════════
   HERO CAROUSEL
════════════════════════════════ */
const SLIDE_MS = 6000
const featured = computed(() => props.resepbest.slice(0, 5))
const activeSlide = ref(0)
const current = computed(() => featured.value[activeSlide.value] || null)

let slideTimer = null
let paused = false
const reduceMotion = typeof window !== 'undefined'
  && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

const stopTimer = () => { clearInterval(slideTimer); slideTimer = null }
const startTimer = () => {
  stopTimer()
  if (reduceMotion || paused || featured.value.length < 2) return
  slideTimer = setInterval(nextSlide, SLIDE_MS)
}

const nextSlide = () => {
  const n = featured.value.length
  if (n) activeSlide.value = (activeSlide.value + 1) % n
}
const prevSlide = () => {
  const n = featured.value.length
  if (n) activeSlide.value = (activeSlide.value - 1 + n) % n
}
const goSlide = (i) => { activeSlide.value = i; startTimer() }

const pause = () => { paused = true; stopTimer() }
const resume = () => { paused = false; startTimer() }

// Swipe di HP
let touchX = null
const onTouchStart = (e) => { touchX = e.touches[0].clientX; pause() }
const onTouchEnd = (e) => {
  if (touchX !== null) {
    const dx = e.changedTouches[0].clientX - touchX
    if (Math.abs(dx) > 50) dx < 0 ? nextSlide() : prevSlide()
  }
  touchX = null
  resume()
}

// Data berubah (mis. reload partial) → pastikan index tetap valid
watch(() => featured.value.length, (n) => {
  if (activeSlide.value >= n) activeSlide.value = 0
  startTimer()
})

/* ════════════════════════════════
   STAT BAR (angka asli, bukan panjang array)
════════════════════════════════ */
const fmt = (n) => Number(n).toLocaleString('id-ID')
const statItems = computed(() => {
  const s = props.stats || {}
  return [
    { n: s.total_resep, l: 'Resep Tersedia' },
    { n: s.total_pengguna, l: 'Pengguna Terdaftar' },
    { n: s.total_bahan ?? 32, l: 'Bahan Bisa Dikenali AI' },
    { n: loadingRekom.value ? null : resepRekomendasi.value.length, l: 'Rekomendasi Saat Ini' },
  ].filter(i => i.n !== null && i.n !== undefined)
})

/* ════════════════════════════════
   LIFECYCLE
════════════════════════════════ */
onMounted(() => {
  fetchRekomendasi()
  rekomTimer = setInterval(() => fetchRekomendasi({ silent: true }), 60000)
  startTimer()
})
onUnmounted(() => { clearInterval(rekomTimer); stopTimer() })
</script>

<template>
  <Head title="Beranda – Resepin Aja" />

  <!-- ═══════ HERO ═══════ -->
  <section class="hero" @mouseenter="pause" @mouseleave="resume"
    @touchstart.passive="onTouchStart" @touchend="onTouchEnd">
    <transition name="bg-swap">
      <div v-if="current?.gambar" class="hero-ambient" :key="activeSlide"
        :style="{ backgroundImage: `url('${storageUrl(current.gambar)}')` }">
      </div>
    </transition>
    <div class="hero-scrim"></div>

    <div class="hero-body" :class="{ 'hero-body--solo': !featured.length }">
      <div class="hero-info">
        <!-- Ada resep unggulan -->
        <template v-if="current">
          <span class="tag tag-fire"><i class="bi bi-fire"></i> Terpopuler</span>

          <transition name="fade-up" mode="out-in">
            <div :key="activeSlide" class="hero-text-block">
              <h1 class="hero-title">{{ current.judul }}</h1>
              <p class="hero-desc">{{ current.deskripsi }}</p>
              <div class="hero-meta">
                <span class="meta-chip"><i class="bi bi-clock"></i> {{ current.wkt_masak }} menit</span>
                <span class="meta-chip"><i class="bi bi-egg-fried"></i> {{ current.jumlah_bahan }} bahan</span>
                <span class="meta-chip star-chip"><i class="bi bi-star-fill"></i> {{ current.bintang || '–' }}</span>
              </div>
              <div>
                <Link :href="`/detailresep/${current.id_resep}`" class="btn-primary">
                  Lihat Resep <i class="bi bi-arrow-right ms-1"></i>
                </Link>
              </div>
            </div>
          </transition>

          <div v-if="featured.length > 1" class="hero-dots" role="tablist" aria-label="Pilih resep unggulan">
            <button v-for="(r, i) in featured" :key="r.id_resep"
              class="dot" :class="{ 'dot-on': i === activeSlide }"
              role="tab" :aria-selected="i === activeSlide" :aria-label="`Slide ${i + 1}: ${r.judul}`"
              @click="goSlide(i)">
            </button>
          </div>
        </template>

        <!-- Belum ada data -->
        <div v-else class="hero-text-block">
          <span class="tag tag-fire"><i class="bi bi-stars"></i> Resepin Aja</span>
          <h1 class="hero-title">Masak apa hari ini?</h1>
          <p class="hero-desc">Cari resep dari bahan yang ada, atau foto bahanmu dan biarkan asisten kami menebaknya.</p>
          <div><Link href="/resepcari" class="btn-primary">Jelajahi Resep <i class="bi bi-arrow-right ms-1"></i></Link></div>
        </div>
      </div>

      <!-- Thumbnail stack -->
      <div v-if="featured.length" class="hero-stack">
        <button v-for="(r, i) in featured" :key="r.id_resep" type="button"
          class="stack-item" :class="{ 'stack-item--on': i === activeSlide }"
          @click="goSlide(i)">
          <img :src="storageUrl(r.gambar)" :alt="r.judul" class="stack-img" loading="lazy" />
          <div class="stack-text">
            <span class="stack-n">{{ String(i + 1).padStart(2, '0') }}</span>
            <span class="stack-name">{{ r.judul }}</span>
            <span class="stack-time"><i class="bi bi-clock"></i> {{ r.wkt_masak }} mnt</span>
          </div>
        </button>
      </div>
    </div>
  </section>

  <!-- ═══════ STAT BAR ═══════ -->
  <div v-if="statItems.length" class="stat-bar">
    <div class="stat-bar-inner">
      <template v-for="(s, i) in statItems" :key="s.l">
        <div v-if="i > 0" class="stat-div"></div>
        <div class="stat-item">
          <span class="stat-n">{{ fmt(s.n) }}</span>
          <span class="stat-l">{{ s.l }}</span>
        </div>
      </template>
    </div>
  </div>

  <!-- ═══════ REKOMENDASI WAKTU ═══════ -->
  <section class="content-section">
    <div class="content-inner">
      <div class="sec-header">
        <div>
          <span class="tag tag-gold">
            <i class="bi bi-clock-history"></i>
            {{ kategoriWaktu || 'Rekomendasi' }}<template v-if="jamRange"> · {{ jamRange }}</template>
          </span>
          <h2 class="section-title" style="margin-top:10px">
            <template v-if="waktuSekarang">Cocok dimasak pukul {{ waktuSekarang }}</template>
            <template v-else>Cocok dimasak sekarang</template>
          </h2>
          <p v-if="deskripsiWaktu" class="rekom-desc">{{ deskripsiWaktu }}</p>
        </div>
      </div>

      <div v-if="durasiIdeal" class="rekom-info">
        <span class="meta-chip rekom-chip"><i class="bi bi-stopwatch"></i> Durasi ideal {{ durasiIdeal }}</span>
        <span v-for="k in kategoriPrioritas" :key="k" class="meta-chip rekom-chip rekom-bahan">
          <i class="bi bi-tag"></i> {{ k }}
        </span>
      </div>
      <p v-if="isFallback" class="rekom-note">
        Belum ada resep di rentang durasi ini — menampilkan resep dengan durasi paling mendekati.
      </p>

      <!-- Skeleton -->
      <div v-if="loadingRekom" class="resep-grid" aria-busy="true" aria-label="Memuat rekomendasi">
        <div v-for="n in 4" :key="n" class="skel-card">
          <div class="skel skel-img"></div>
          <div class="skel skel-line"></div>
          <div class="skel skel-line skel-line--short"></div>
        </div>
      </div>

      <div v-else-if="rekomError" class="empty-state">
        <i class="bi bi-wifi-off"></i>
        <h3>Rekomendasi gagal dimuat</h3>
        <p><button type="button" class="retry-btn" @click="fetchRekomendasi()">Coba lagi</button></p>
      </div>

      <div v-else-if="resepRekomendasi.length" class="resep-grid">
        <div v-for="r in resepRekomendasi" :key="r.id_resep" class="rekom-item">
          <ResepCard :resepData="r" />
          <div class="rekom-alasan">
            <span class="rekom-skor">{{ Math.round((r.skor_total || 0) * 100) }}% cocok</span>
            <span v-if="r.bahan_cocok" class="rekom-why"><i class="bi bi-basket"></i> {{ r.bahan_cocok }}</span>
          </div>
        </div>
      </div>

      <div v-else class="empty-state">
        <i class="bi bi-journal-x"></i>
        <h3>Belum ada resep yang cocok untuk waktu ini</h3>
      </div>
    </div>
  </section>

  <!-- ═══════ FEATURE CALLOUT ═══════ -->
  <div class="callout-band">
    <div class="callout-inner">
      <div class="callout-item">
        <i class="bi bi-stars callout-icon"></i>
        <div>
          <h4 class="callout-h">Rekomendasi Cerdas</h4>
          <p class="callout-p">Resep disesuaikan dengan waktu makan kamu</p>
        </div>
      </div>
      <div class="callout-item">
        <i class="bi bi-camera callout-icon"></i>
        <div>
          <h4 class="callout-h">Deteksi Bahan</h4>
          <p class="callout-p">Foto bahan di dapur, cari resep otomatis</p>
        </div>
      </div>
      <div class="callout-item">
        <i class="bi bi-bookmark-heart callout-icon"></i>
        <div>
          <h4 class="callout-h">Simpan Favorit</h4>
          <p class="callout-p">Kumpulkan resep terbaik dalam satu koleksi</p>
        </div>
      </div>
      <div class="callout-item">
        <i class="bi bi-pencil-square callout-icon"></i>
        <div>
          <h4 class="callout-h">Bagikan Resepmu</h4>
          <p class="callout-p">Upload kreasi masakan sendiri ke komunitas</p>
        </div>
      </div>
    </div>
  </div>

  <!-- ═══════ RESEP TERBARU ═══════ -->
  <section class="content-section">
    <div class="content-inner">
      <div class="sec-header">
        <div>
          <span class="tag tag-gold"><i class="bi bi-stars"></i> Minggu Ini</span>
          <h2 class="section-title" style="margin-top:10px">Resep Pilihan Terbaru</h2>
        </div>
        <Link href="/resepcari" class="see-all">
          Lihat Semua <i class="bi bi-arrow-right"></i>
        </Link>
      </div>
      <div v-if="resepbaru.length" class="resep-grid">
        <ResepCard v-for="r in resepbaru" :key="r.id_resep" :resepData="r" />
      </div>
      <div v-else class="empty-state">
        <i class="bi bi-journal-plus"></i>
        <h3>Belum ada resep baru</h3>
      </div>
    </div>
  </section>

  <div style="height:60px"></div>
</template>

<style scoped>
/* ── HERO ── */
.hero {
  position: relative; min-height: 90vh; display: flex; align-items: center;
  overflow: hidden; width: 100%; background: var(--bg);
}
.hero-ambient {
  position: absolute; inset: 0;
  background-size: cover; background-position: center;
  filter: blur(2px) brightness(0.3) saturate(0.6);
  transform: scale(1.05);
}
[data-theme="light"] .hero-ambient { filter: blur(2px) brightness(1.05) saturate(0.45); }

/* Crossfade: dua layer bertumpuk, tanpa celah kosong di tengah transisi */
.bg-swap-enter-active, .bg-swap-leave-active { transition: opacity 0.9s ease; }
.bg-swap-enter-from, .bg-swap-leave-to { opacity: 0; }

/* Scrim ikut warna tema (hitam/putih), bukan krem sisa tema lama */
.hero-scrim {
  position: absolute; inset: 0;
  background: linear-gradient(110deg,
    color-mix(in srgb, var(--bg) 90%, transparent) 30%,
    color-mix(in srgb, var(--bg) 55%, transparent) 65%,
    color-mix(in srgb, var(--bg) 20%, transparent) 100%);
}

.hero-body {
  position: relative; z-index: 2; width: 100%; padding: 90px 48px 70px;
  display: grid; grid-template-columns: 1fr 400px; gap: 60px; align-items: center;
}
.hero-body--solo { grid-template-columns: 1fr; max-width: 760px; }
.hero-info { display: flex; flex-direction: column; gap: 22px; }
.hero-text-block { display: flex; flex-direction: column; gap: 16px; }
.fade-up-enter-active { transition: all 0.5s cubic-bezier(0.2,0,0,1); }
.fade-up-leave-active { transition: all 0.28s; }
.fade-up-enter-from { opacity: 0; transform: translateY(18px); }
.fade-up-leave-to { opacity: 0; }

.hero-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(2.4rem, 4.5vw, 4.2rem);
  font-weight: 900; color: var(--text); line-height: 1.1; margin: 0;
}
.hero-desc {
  font-size: 15px; color: var(--text2); line-height: 1.7; margin: 0; max-width: 60ch;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}

.hero-meta { display: flex; flex-wrap: wrap; gap: 8px; }
.meta-chip {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 500; padding: 6px 13px; border-radius: 50px;
  background: var(--gold-bg); border: 1px solid var(--border2); color: var(--text2);
}
.star-chip i { color: var(--gold); }

.hero-dots { display: flex; gap: 8px; }
.dot {
  width: 26px; height: 4px; border-radius: 4px; border: none; cursor: pointer;
  background: var(--border2); transition: all 0.3s; padding: 0;
}
.dot-on { width: 44px; background: var(--gold); }

/* Stack */
.hero-stack { display: flex; flex-direction: column; gap: 10px; }
.stack-item {
  display: flex; align-items: center; gap: 12px; width: 100%; text-align: left;
  padding: 10px 12px; border-radius: 14px; cursor: pointer; color: inherit;
  border: 1px solid var(--border);
  background: color-mix(in srgb, var(--bg2) 55%, transparent);
  transition: all 0.2s;
}
.stack-item:hover { border-color: var(--gold-bd); background: var(--gold-bg); }
.stack-item--on { border-color: var(--gold-bd); background: var(--gold-bg); }
.stack-img { width: 60px; height: 60px; border-radius: 10px; object-fit: cover; flex-shrink: 0; background: var(--bg3); }
.stack-text { display: flex; flex-direction: column; gap: 2px; overflow: hidden; min-width: 0; }
.stack-n { font-size: 10px; font-weight: 700; color: var(--gold); }
.stack-name { font-size: 13px; font-weight: 500; color: var(--text); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stack-time { font-size: 11px; color: var(--text3); display: flex; align-items: center; gap: 4px; }

/* ── STAT BAR ── */
.stat-bar { background: var(--gold-bg); border-top: 1px solid var(--gold-bd); border-bottom: 1px solid var(--gold-bd); padding: 28px 48px; }
.stat-bar-inner { display: flex; align-items: center; justify-content: space-around; flex-wrap: wrap; gap: 16px; }
.stat-item { text-align: center; }
.stat-n { display: block; font-family: 'Playfair Display', serif; font-size: 2.2rem; font-weight: 700; color: var(--gold); line-height: 1; font-variant-numeric: tabular-nums; }
.stat-l { font-size: 12px; color: var(--text3); font-weight: 500; margin-top: 4px; display: block; }
.stat-div { width: 1px; height: 44px; background: var(--gold-bd); flex-shrink: 0; }

/* ── CONTENT SECTION ── */
.content-section { padding: 60px 0 0; }
.content-inner { padding: 0 48px; }
.sec-header {
  display: flex; align-items: flex-end; justify-content: space-between;
  margin-bottom: 28px; flex-wrap: wrap; gap: 12px;
}
.see-all {
  display: inline-flex; align-items: center; gap: 8px;
  font-size: 13px; font-weight: 600; color: var(--gold);
  border-bottom: 1px solid var(--gold-bd); padding-bottom: 2px; transition: all 0.18s;
}
.see-all:hover { color: var(--gold-light); border-color: var(--gold-light); }

/* ── REKOMENDASI INFO ── */
.rekom-desc { font-size: 13px; color: var(--text3); margin: 6px 0 0; }
.rekom-info { display: flex; flex-wrap: wrap; gap: 8px; margin: -12px 0 24px; }
.rekom-chip { background: var(--gold-bg); border-color: var(--gold-bd); color: var(--text2); }
.rekom-chip i { color: var(--gold); }
.rekom-bahan { text-transform: capitalize; }
.rekom-item { display: flex; flex-direction: column; gap: 8px; }
.rekom-alasan { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; padding: 0 4px; font-size: 12px; }
.rekom-skor { font-weight: 700; color: var(--gold); }
.rekom-why { color: var(--text3); display: inline-flex; align-items: center; gap: 4px; }
.rekom-why i { color: var(--gold); }
.rekom-note { font-size: 12px; color: var(--text3); font-style: italic; margin: -12px 0 20px; }

.retry-btn {
  margin-top: 6px; background: var(--gold); color: var(--accent-text); border: none;
  padding: 8px 18px; border-radius: 50px; font-weight: 600; font-size: 13px; cursor: pointer;
}

/* ── SKELETON ── */
.skel-card {
  background: var(--bg2); border: 1px solid var(--border); border-radius: var(--radius-lg);
  padding: 12px; display: flex; flex-direction: column; gap: 10px;
}
.skel {
  border-radius: 8px;
  background: linear-gradient(90deg, var(--bg3) 25%, var(--bg4) 50%, var(--bg3) 75%);
  background-size: 200% 100%;
  animation: shimmer 1.3s infinite linear;
}
.skel-img { height: 170px; border-radius: 12px; }
.skel-line { height: 12px; }
.skel-line--short { width: 55%; }
@keyframes shimmer { from { background-position: 200% 0; } to { background-position: -200% 0; } }

/* ── CALLOUT BAND ── */
.callout-band { background: var(--bg2); border-top: 1px solid var(--border); border-bottom: 1px solid var(--border); padding: 40px 48px; margin-top: 60px; }
.callout-inner { display: grid; grid-template-columns: repeat(4,1fr); gap: 24px; }
.callout-item { display: flex; align-items: flex-start; gap: 14px; }
.callout-icon { font-size: 28px; color: var(--gold); flex-shrink: 0; margin-top: 2px; }
.callout-h { font-size: 15px; font-weight: 600; color: var(--text); margin-bottom: 4px; }
.callout-p { font-size: 13px; color: var(--text3); line-height: 1.55; }

/* ── RESPONSIVE ── */
@media (max-width: 1100px) {
  .hero-body { grid-template-columns: 1fr; padding: 90px 32px 60px; gap: 40px; }
  .hero-stack { flex-direction: row; overflow-x: auto; padding-bottom: 4px; }
  .stack-item { flex-shrink: 0; width: 220px; }
  .callout-inner { grid-template-columns: repeat(2,1fr); }
}
@media (max-width: 768px) {
  .hero { min-height: 75vh; }
  .hero-body { padding: 80px 20px 56px; }
  .hero-stack { display: none; }
  .stat-bar { padding: 22px 20px; }
  .stat-div { display: none; }
  .stat-bar-inner { display: grid; grid-template-columns: repeat(2, 1fr); gap: 18px; }
  .content-inner { padding: 0 20px; }
  .callout-band { padding: 32px 20px; }
  .callout-inner { grid-template-columns: 1fr; gap: 16px; }
}
</style>