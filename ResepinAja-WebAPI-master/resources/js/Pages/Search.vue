<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { Head, usePage } from '@inertiajs/vue3'
import { motion } from 'motion-v'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import App from './App.vue';
import ResepCard from './components/ResepCard.vue';
import ScrollWords from './components/ScrollWords.vue';
import { cardIn, cardHover, cardPress, ease } from './composables/motionPresets'

// Persistent layout: chatbot & navbar tidak di-reset saat masuk halaman ini
defineOptions({ layout: App })

const dataResep = ref([]);
const isLoading = ref(false);

const emptyForm = () => ({
  cari_resep: '', user_resep: '', ktg_masak: [], tgl_masak: [],
  cari_bahan: '', sort: '', rating: [], ids: null, rekomendasi: ''
});
const form = ref(emptyForm());

const kategoriResep = ["Makanan Ringan","Makanan Berat","Minuman","Snack","Dessert"];
const ratingOptions = [5,4,3,2,1,0];
const sortOptions = [{val:'',label:'Relevansi'},{val:'terbaru',label:'Terbaru'},{val:'rating',label:'Rating Tertinggi'},{val:'tercepat',label:'Tercepat'}];
const waktuLabel = { cepat: 'Cepat <30 mnt', lama: 'Lama >30 mnt' };
const rekomLabel = { pagi: 'Sarapan Pagi', siang: 'Makan Siang', sore: 'Camilan Sore', malam: 'Makan Malam', larut: 'Larut Malam' };
// Nama sort lama dari chatbot → nilai dropdown
const SORT_ALIAS = { rating_desc: 'rating', tgl_desc: 'terbaru' };

/* ════════════════════════════════
   BACA FILTER DARI URL
   Menerima `key[]=a&key[]=b`, `key=a`, dan `key=a,b`
   → link dari chatbot tetap terbaca walau formatnya beda-beda
════════════════════════════════ */
const getArr = (u, k) =>
  [...u.getAll(`${k}[]`), ...u.getAll(k)]
    .flatMap(v => String(v).split(','))
    .map(v => v.trim())
    .filter(Boolean);

const WAKTU_ALIAS = { cepat: 'cepat', fast: 'cepat', '0-30': 'cepat', lama: 'lama', slow: 'lama', '30+': 'lama' };

const readWaktu = (u) => {
  const raw = [...getArr(u, 'tgl_masak'), ...getArr(u, 'waktu'), ...getArr(u, 'waktu_masak')];
  const maxWaktu = Number(u.get('max_waktu'));
  if (maxWaktu && maxWaktu <= 30) raw.push('cepat');
  return [...new Set(raw.map(v => WAKTU_ALIAS[v.toLowerCase()]).filter(Boolean))];
};

const readRating = (u) => {
  const list = getArr(u, 'rating').map(Number);
  // Link lama: min_rating & max_rating → diubah jadi pill rating
  const min = u.get('min_rating'), max = u.get('max_rating');
  if (min !== null) {
    for (let r = Math.max(0, +min); r <= Math.min(5, max !== null ? +max : 5); r++) list.push(r);
  }
  if (u.get('rating_lowest')) list.push(0, 1, 2);
  return [...new Set(list.filter(n => !Number.isNaN(n)))];
};

// DIUBAH: query bisa diberikan langsung (dari URL Inertia), bukan hanya window.location
const updateFromURL = (search = window.location.search) => {
  const u = new URLSearchParams(search);
  const sort = u.get('sort') || '';
  form.value = {
    cari_resep: u.get('cari_resep') || '',
    user_resep: getArr(u, 'user_resep').join(','),
    ktg_masak: getArr(u, 'ktg_masak'),
    tgl_masak: readWaktu(u),
    cari_bahan: u.get('cari_bahan') || '',
    sort: SORT_ALIAS[sort] || sort,
    rating: readRating(u),
    ids: u.get('ids') || null,
    rekomendasi: u.get('rekomendasi') || '',
  };
};

/* ════════════════════════════════
   FETCH
════════════════════════════════ */
const buildParams = () => {
  const p = new URLSearchParams();
  const app = (k, arr) => arr.forEach(v => p.append(k, v));
  if (form.value.ids) p.append('ids', form.value.ids);
  if (form.value.rekomendasi) p.append('rekomendasi', form.value.rekomendasi);
  if (form.value.cari_resep) p.append('cari_resep', form.value.cari_resep);
  const users = String(form.value.user_resep || '').split(',').map(u => u.trim()).filter(Boolean);
  app('user_resep[]', users);
  app('ktg_masak[]', form.value.ktg_masak);
  app('tgl_masak[]', form.value.tgl_masak);
  app('rating[]', form.value.rating);
  if (form.value.cari_bahan) p.append('cari_bahan', form.value.cari_bahan);
  if (form.value.sort) p.append('sort', form.value.sort);
  return p;
};

// Simpan URL tanpa merusak state Inertia (tombol back tetap jalan)
const syncUrl = (qs, replace) => {
  const url = '/resepcari' + (qs ? '?' + qs : '');
  const st = window.history.state || {};
  const state = st.page ? { ...st, page: { ...st.page, url } } : st;
  window.history[replace ? 'replaceState' : 'pushState'](state, '', url);
};

let requestId = 0;
const fetchResep = async ({ replace = false } = {}) => {
  const id = ++requestId;
  isLoading.value = true;
  const qs = buildParams().toString();
  syncUrl(qs, replace);
  try {
    const res = await fetch('/api/resepcari?' + qs);
    const json = await res.json();
    if (id === requestId) dataResep.value = json.data || [];   // abaikan respon lama yang telat datang
  } catch (e) { console.error(e); }
  finally {
    if (id === requestId) {
      isLoading.value = false;
      await nextTick();
      ScrollTrigger.refresh();
    }
  }
};

const resetFilters = () => { form.value = emptyForm(); fetchResep(); };

const removeFrom = (key, val) => {
  form.value[key] = form.value[key].filter(x => x !== val);
  fetchResep();
};
const clearField = (key) => { form.value[key] = key === 'ids' ? null : ''; fetchResep(); };

// Mengubah filter manual saat sedang melihat hasil rekomendasi/pilihan asisten
// → keluar dari mode itu, karena backend memprosesnya terpisah dari filter biasa
const applyFilters = () => {
  form.value.ids = null;
  form.value.rekomendasi = '';
  fetchResep();
};

const activeCount = computed(() => {
  const f = form.value;
  return (f.cari_resep ? 1 : 0) + (f.user_resep ? 1 : 0) + (f.cari_bahan ? 1 : 0) + (f.sort ? 1 : 0)
    + (f.ids ? 1 : 0) + (f.rekomendasi ? 1 : 0)
    + f.ktg_masak.length + f.tgl_masak.length + f.rating.length;
});
const sortLabel = computed(() => sortOptions.find(s => s.val === form.value.sort)?.label || '');

const onPopState = () => { updateFromURL(); fetchResep({ replace: true }); };

// DIUBAH: chatbot mengganti URL di halaman ini → baca filter baru & cari ulang
// (pill "Minuman" dll. ikut terpilih)
const onChatbotUrl = (e) => {
  const u = new URL(e.detail?.url || window.location.href, window.location.origin);
  updateFromURL(u.search);
  fetchResep({ replace: true });
  window.scrollTo({ top: 0, behavior: 'smooth' });
};

/* ════════════════════════════════
   DIUBAH: ikuti URL dari Inertia
   Saat user sudah di /resepcari lalu chatbot mengarahkan ke
   /resepcari?ktg_masak[]=Minuman, komponen ini bisa saja TIDAK dipasang ulang.
   Karena itu URL halaman (page.url) dipantau: setiap berubah → baca filter → cari ulang.
════════════════════════════════ */
const page = usePage();
const queryDari = (url) => new URL(url || '/', window.location.origin);

watch(() => page.url, (url) => {
  const u = queryDari(url);
  if (u.pathname !== '/resepcari') return;
  updateFromURL(u.search);
  fetchResep({ replace: true });
});

onMounted(() => {
  // page.url sudah berisi query dari server, lebih andal daripada window.location saat transisi
  const u = queryDari(page.url);
  updateFromURL(u.search || window.location.search);
  fetchResep({ replace: true });   // replace → tidak ada entri history ganda saat pertama dibuka
  window.addEventListener('popstate', onPopState);
  window.addEventListener('resepin:url-change', onChatbotUrl);
});
onUnmounted(() => {
  window.removeEventListener('popstate', onPopState);
  window.removeEventListener('resepin:url-change', onChatbotUrl);
});
</script>

<template>
  <Head title="Temukan Resep – Resepin Aja" />

  <div class="browse-wrap">
    <div class="browse-layout">

      <!-- ── LEFT SIDEBAR FILTER ── -->
      <aside class="filter-sidebar" data-lenis-prevent>
        <div class="filter-sidebar-head">
          <h3 class="filter-title"><i class="bi bi-sliders2"></i> Filter</h3>
          <button v-if="activeCount" @click="resetFilters" class="reset-link">Reset</button>
        </div>

        <div class="filter-section">
          <label class="filter-label">Nama Resep</label>
          <div class="search-field">
            <i class="bi bi-search sf-icon"></i>
            <input v-model="form.cari_resep" @keyup.enter="applyFilters" type="text" class="sf-input" placeholder="Cari resep..." />
          </div>
        </div>

        <div class="filter-section">
          <label class="filter-label">Pembuat</label>
          <input v-model="form.user_resep" @keyup.enter="applyFilters" type="text" class="field-input" placeholder="Nama pengguna..." />
        </div>

        <div class="filter-section">
          <label class="filter-label">Bahan</label>
          <input v-model="form.cari_bahan" @keyup.enter="applyFilters" type="text" class="field-input" placeholder="Telur, ayam..." />
        </div>

        <div class="filter-section">
          <label class="filter-label">Urutkan</label>
          <select v-model="form.sort" class="field-input field-select">
            <option v-for="s in sortOptions" :key="s.val" :value="s.val">{{ s.label }}</option>
          </select>
        </div>

        <div class="filter-section">
          <label class="filter-label">Kategori</label>
          <div class="pill-group">
            <label v-for="k in kategoriResep" :key="k" class="pill" :class="{'pill--on': form.ktg_masak.includes(k)}">
              <input type="checkbox" v-model="form.ktg_masak" :value="k" class="d-none" />
              <i v-if="form.ktg_masak.includes(k)" class="bi bi-check-lg"></i>
              {{ k }}
            </label>
          </div>
        </div>

        <div class="filter-section">
          <label class="filter-label">Waktu Masak</label>
          <div class="pill-group">
            <label class="pill" :class="{'pill--on': form.tgl_masak.includes('cepat')}">
              <input type="checkbox" v-model="form.tgl_masak" value="cepat" class="d-none" />
              <i class="bi" :class="form.tgl_masak.includes('cepat') ? 'bi-check-lg' : 'bi-lightning-charge'"></i> Cepat ≤30 mnt
            </label>
            <label class="pill" :class="{'pill--on': form.tgl_masak.includes('lama')}">
              <input type="checkbox" v-model="form.tgl_masak" value="lama" class="d-none" />
              <i class="bi" :class="form.tgl_masak.includes('lama') ? 'bi-check-lg' : 'bi-hourglass-split'"></i> Lama >30 mnt
            </label>
          </div>
        </div>

        <div class="filter-section">
          <label class="filter-label">Rating</label>
          <div class="pill-group">
            <label v-for="r in ratingOptions" :key="r" class="pill" :class="{'pill--on': form.rating.includes(r)}">
              <input type="checkbox" v-model="form.rating" :value="r" class="d-none" />
              <i v-if="form.rating.includes(r)" class="bi bi-check-lg"></i>
              {{ r }} ★
            </label>
          </div>
        </div>

        <button @click="applyFilters" class="btn-primary" style="width:100%; justify-content:center; margin-top:8px">
          <i class="bi bi-check-lg"></i> Terapkan Filter
        </button>
      </aside>

      <!-- ── MAIN CONTENT ── -->
      <div class="browse-main">
        <div class="browse-topbar">
          <div>
            <ScrollWords tag="h1" class="section-title" text="Temukan *Resep*" start="top 95%" />
            <p class="browse-count">{{ isLoading ? 'Mencari...' : `${dataResep.length} resep ditemukan` }}</p>
          </div>

          <!-- Chip filter aktif (semua jenis filter, termasuk dari chatbot) -->
          <div class="active-chips" v-if="activeCount">
            <span v-if="form.rekomendasi" class="achip">
              <i class="bi bi-stars"></i> Rekomendasi {{ rekomLabel[form.rekomendasi] || form.rekomendasi }}
              <button type="button" aria-label="Hapus rekomendasi" @click="clearField('rekomendasi')"><i class="bi bi-x"></i></button>
            </span>
            <span v-if="form.ids" class="achip">
              <i class="bi bi-stars"></i> Pilihan asisten
              <button type="button" aria-label="Hapus pilihan asisten" @click="clearField('ids')"><i class="bi bi-x"></i></button>
            </span>
            <span v-if="form.cari_resep" class="achip">
              {{ form.cari_resep }}
              <button type="button" aria-label="Hapus filter nama" @click="clearField('cari_resep')"><i class="bi bi-x"></i></button>
            </span>
            <span v-if="form.cari_bahan" class="achip">
              Bahan: {{ form.cari_bahan }}
              <button type="button" aria-label="Hapus filter bahan" @click="clearField('cari_bahan')"><i class="bi bi-x"></i></button>
            </span>
            <span v-if="form.user_resep" class="achip">
              Oleh: {{ form.user_resep }}
              <button type="button" aria-label="Hapus filter pembuat" @click="clearField('user_resep')"><i class="bi bi-x"></i></button>
            </span>
            <span v-for="w in form.tgl_masak" :key="w" class="achip">
              <i class="bi" :class="w === 'cepat' ? 'bi-lightning-charge' : 'bi-hourglass-split'"></i> {{ waktuLabel[w] || w }}
              <button type="button" :aria-label="`Hapus filter ${waktuLabel[w]}`" @click="removeFrom('tgl_masak', w)"><i class="bi bi-x"></i></button>
            </span>
            <span v-for="k in form.ktg_masak" :key="k" class="achip">
              {{ k }}
              <button type="button" :aria-label="`Hapus filter ${k}`" @click="removeFrom('ktg_masak', k)"><i class="bi bi-x"></i></button>
            </span>
            <span v-for="r in form.rating" :key="'r' + r" class="achip">
              {{ r }} ★
              <button type="button" :aria-label="`Hapus filter rating ${r}`" @click="removeFrom('rating', r)"><i class="bi bi-x"></i></button>
            </span>
            <span v-if="form.sort" class="achip">
              Urut: {{ sortLabel }}
              <button type="button" aria-label="Hapus urutan" @click="clearField('sort')"><i class="bi bi-x"></i></button>
            </span>
          </div>
        </div>

        <!-- Skeleton loading -->
        <div v-if="isLoading" class="resep-grid">
          <div class="skeleton" v-for="i in 9" :key="i"></div>
        </div>
        <div v-else-if="dataResep.length" class="resep-grid browse-grid">
          <motion.div
            v-for="(r, i) in dataResep"
            :key="r.id_resep"
            class="card-motion"
            v-bind="cardIn((i % 4) * 0.07)"
            :whileHover="cardHover"
            :whilePress="cardPress"
          >
            <ResepCard :resepData="r" />
          </motion.div>
        </div>
        <motion.div
          v-else
          class="empty-state"
          :initial="{ opacity: 0, y: 24 }"
          :animate="{ opacity: 1, y: 0 }"
          :transition="{ duration: 0.6, ease }"
        >
          <i class="bi bi-search-heart"></i>
          <h3>Resep tidak ditemukan</h3>
          <p>Coba ubah filter atau kata kunci pencarian</p>
          <button @click="resetFilters" class="btn-primary" style="margin: 16px auto 0; display:inline-flex">Reset Filter</button>
        </motion.div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.browse-wrap { width: 100%; padding: 32px 0 80px; }
.browse-layout { display: grid; grid-template-columns: 280px 1fr; gap: 0; align-items: start; min-height: 70vh; }

/* Sidebar */
.filter-sidebar {
  position: sticky; top: 80px; padding: 24px;
  background: var(--bg2); border-right: 1px solid var(--border);
  height: calc(100vh - 80px); overflow-y: auto;
  display: flex; flex-direction: column; gap: 0;
}
.filter-sidebar-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 20px; }
.filter-title { font-family: 'Playfair Display', serif; font-size: 1.2rem; font-weight: 700; color: var(--text); display: flex; align-items: center; gap: 8px; }
.filter-title i { color: var(--gold); }
.reset-link { font-size: 12px; color: var(--danger); background: none; border: none; cursor: pointer; padding: 4px 8px; border-radius: 6px; transition: background 0.15s; }
.reset-link:hover { background: var(--danger-bg); }

.filter-section { margin-bottom: 20px; }
.filter-label { display: block; font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.07em; color: var(--text3); margin-bottom: 8px; }
.search-field { display: flex; align-items: center; gap: 10px; background: var(--bg3); border: 1px solid var(--border); border-radius: 10px; padding: 0 12px; transition: border-color 0.15s; }
.search-field:focus-within { border-color: var(--gold); }
.sf-icon { color: var(--text3); font-size: 15px; flex-shrink: 0; }
.sf-input { flex: 1; background: none; border: none; outline: none; padding: 10px 0; font-size: 13px; color: var(--text); font-family: 'Outfit', sans-serif; }
.sf-input::placeholder { color: var(--text4); }
.field-select { appearance: none; cursor: pointer; }

.pill-group { display: flex; flex-wrap: wrap; gap: 6px; }
.pill {
  font-size: 12px; font-weight: 500; padding: 5px 12px; border-radius: 50px;
  background: var(--bg3); border: 1px solid var(--border);
  color: var(--text2); cursor: pointer; transition: all 0.15s;
  display: inline-flex; align-items: center; gap: 5px; user-select: none;
}
.pill:hover { border-color: var(--gold-bd); color: var(--text); }
/* DIUBAH: pill aktif terisi penuh supaya jelas terklik (dulu hanya garis tipis) */
.pill--on {
  background: var(--gold) !important; border-color: var(--gold) !important;
  color: var(--accent-text) !important; font-weight: 600;
  box-shadow: 0 2px 10px rgba(0,0,0,0.12);
}
.pill--on:hover { background: var(--gold-light) !important; color: var(--accent-text) !important; }
.pill i.bi-check-lg { font-size: 13px; }

/* Main */
.browse-main { padding: 0 32px; }
.browse-topbar { margin-bottom: 28px; display: flex; align-items: flex-end; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.browse-count { font-size: 13px; color: var(--text3); margin-top: 4px; }
.active-chips { display: flex; flex-wrap: wrap; gap: 8px; }
.achip {
  display: inline-flex; align-items: center; gap: 7px;
  font-size: 12px; font-weight: 500; background: var(--gold-bg); border: 1px solid var(--gold-bd);
  color: var(--gold); padding: 4px 6px 4px 11px; border-radius: 50px;
}
.achip button {
  display: inline-flex; align-items: center; justify-content: center;
  width: 18px; height: 18px; border-radius: 50%; padding: 0;
  background: none; border: none; color: inherit; cursor: pointer; opacity: 0.7;
}
.achip button:hover { opacity: 1; background: var(--gold-bg); }

.browse-grid { grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); }
.card-motion { height: 100%; will-change: transform; }
.card-motion > * { height: 100%; }

.skeleton { height: 310px; border-radius: 16px; background: var(--bg3); animation: shimmer 1.6s infinite; background-size: 200% 100%; background-image: linear-gradient(90deg, var(--bg3) 0%, var(--bg4) 50%, var(--bg3) 100%); }
@keyframes shimmer { 0%{background-position:-200% 0} 100%{background-position:200% 0} }

@media (max-width: 900px) {
  .browse-layout { grid-template-columns: 1fr; }
  .filter-sidebar { position: static; height: auto; border-right: none; border-bottom: 1px solid var(--border); }
  .browse-main { padding: 24px 20px; }
}
</style>