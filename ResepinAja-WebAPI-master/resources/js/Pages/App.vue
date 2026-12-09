<script setup>
import "bootstrap-icons/font/bootstrap-icons.css";
import 'lenis/dist/lenis.css'
import { Link, usePage, router } from '@inertiajs/vue3'
import { initLenis, destroyLenis, getLenis } from './composables/useSmoothScroll'
import Login from './Login.vue';
import Logout from './Logout.vue';
import Register from './Register.vue';
import Searchbar from './components/Searchbar.vue';
import { ref, computed, nextTick, onMounted, onUnmounted } from 'vue'
import axios from 'axios'

/* ════════════════════════════════
   KONFIGURASI
════════════════════════════════ */
const DEFAULT_THRESHOLD = 45   // dipakai jika backend belum mengirim `threshold`
const MAX_FILES = 6            // batas foto sekali kirim
const MAX_IMAGE_DIM = 640      // sisi terpanjang setelah kompresi (model cuma butuh 224×224)

// Tiap kalimat memicu cabang berbeda di chatbot_server.py
const quickReplies = [
  'Rekomendasi untuk sekarang',   // → rekomendasi sesuai jam (sama dengan Beranda)
  'Resep sarapan yang cepat',     // → filter Cepat ≤15 mnt
  'Minuman rating tinggi',        // → kategori Minuman + rating 3–5
  'Cara pakai deteksi bahan',     // → penjelasan fitur foto
]

// Isi url-nya; tombol dengan url kosong tidak ditampilkan
const socials = [
  { icon: 'instagram', label: 'Instagram', url: '' },
  { icon: 'facebook',  label: 'Facebook',  url: '' },
  { icon: 'tiktok',    label: 'TikTok',    url: '' },
].filter(s => s.url)

/* ════════════════════════════════
   STATE
════════════════════════════════ */
const page = usePage()
// computed → tetap ter-update setelah login/logout walau layout persistent
const userData = computed(() => page.props.auth_user)

const message = ref('')
const chats = ref([])
const isOpen = ref(false)
const imageFiles = ref([])
const imagePreviews = ref([])
const fileNotice = ref('')
const loading = ref(false)
const currentTime = ref('')
const scrolled = ref(false)
const mobileMenuOpen = ref(false)
const year = new Date().getFullYear()

const messagesEl = ref(null)
const galleryInput = ref(null)
const cameraInput = ref(null)

const previewUrls = new Set()   // semua object URL, di-revoke saat unmount

/* ════════════════════════════════
   TEMA
════════════════════════════════ */
const readTheme = () => {
  try {
    const saved = localStorage.getItem('ra-theme')
    return saved ? saved === 'dark' : true
  } catch { return true }
}
const isDark = ref(typeof window !== 'undefined' ? readTheme() : true)

const applyTheme = (dark) => {
  if (typeof document === 'undefined') return
  const mode = dark ? 'dark' : 'light'
  const root = document.documentElement
  root.setAttribute('data-theme', mode)
  root.setAttribute('data-bs-theme', mode)
  root.style.colorScheme = mode
  document.querySelector('meta[name="theme-color"]')?.setAttribute('content', dark ? '#090909' : '#ffffff')
  try { localStorage.setItem('ra-theme', mode) } catch {}
}
applyTheme(isDark.value)

const toggleTheme = () => {
  isDark.value = !isDark.value
  applyTheme(isDark.value)
}

/* ════════════════════════════════
   LIFECYCLE
════════════════════════════════ */
let timeInterval = null
let removeNavListener = null

const updateTime = () => {
  currentTime.value = new Date().toLocaleString('id-ID', {
    timeZone: 'Asia/Jakarta', hour: '2-digit', minute: '2-digit',
    day: '2-digit', month: 'short', year: 'numeric'
  })
}

const onScroll = () => { scrolled.value = window.scrollY > 24 }
const pauseLenis = () => getLenis()?.stop()
const resumeLenis = () => getLenis()?.start()

// Setelah pindah halaman: tutup menu mobile & bersihkan sisa backdrop modal
const onNavigate = () => {
  mobileMenuOpen.value = false
  if (!document.querySelector('.modal.show')) {
    document.querySelectorAll('.modal-backdrop').forEach(el => el.remove())
    document.body.classList.remove('modal-open')
    document.body.style.removeProperty('overflow')
    document.body.style.removeProperty('padding-right')
    resumeLenis()
  }
}

onMounted(() => {
  updateTime()
  timeInterval = setInterval(updateTime, 30000)

  onScroll()
  window.addEventListener('scroll', onScroll, { passive: true })

  initLenis()
  document.addEventListener('show.bs.modal', pauseLenis)
  document.addEventListener('hidden.bs.modal', resumeLenis)
  removeNavListener = router.on('navigate', onNavigate)
})

onUnmounted(() => {
  clearInterval(timeInterval)
  previewUrls.forEach(url => URL.revokeObjectURL(url))
  previewUrls.clear()
  window.removeEventListener('scroll', onScroll)
  document.removeEventListener('show.bs.modal', pauseLenis)
  document.removeEventListener('hidden.bs.modal', resumeLenis)
  removeNavListener?.()
  destroyLenis()
})

/* ════════════════════════════════
   CHATBOT – UTIL
════════════════════════════════ */
const scrollToBottom = () => nextTick(() => {
  const el = messagesEl.value
  if (el) el.scrollTop = el.scrollHeight
})

const toggleChat = () => { isOpen.value = !isOpen.value; if (isOpen.value) scrollToBottom() }

// Push lalu kembalikan versi reaktifnya → jawaban selalu masuk ke bubble yang benar
const pushChat = (data) => {
  chats.value.push({ user: '', userImages: [], bot: null, result: null, ...data })
  scrollToBottom()
  return chats.value[chats.value.length - 1]
}

// URL internal lewat Inertia (tanpa reload), URL luar lewat browser
// DIUBAH: kalau tujuannya halaman yang SEDANG dibuka (mis. sudah di /resepcari),
// cukup ganti URL lalu kirim event → halaman membaca filter baru sendiri.
// Inertia visit ke halaman yang sama tidak selalu memasang ulang komponennya.
const URL_EVENT = 'resepin:url-change'
const goTo = (url) => {
  try {
    const u = new URL(url, window.location.origin)
    if (u.origin === window.location.origin) {
      const target = u.pathname + u.search
      if (u.pathname === window.location.pathname) {
        const st = window.history.state || {}
        const state = st.page ? { ...st, page: { ...st.page, url: target } } : st
        window.history.pushState(state, '', target)
        window.dispatchEvent(new CustomEvent(URL_EVENT, { detail: { url: target } }))
        return
      }
      return router.visit(target, { preserveState: false })
    }
  } catch {}
  window.location.href = url
}

const formatLabel = (label = '') => String(label).replace(/[_-]+/g, ' ').trim()

/* ════════════════════════════════
   CHATBOT – TEKS
════════════════════════════════ */
const sendMessage = async (preset) => {
  const msg = (typeof preset === 'string' ? preset : message.value).trim()
  if (!msg || loading.value) return
  message.value = ''

  const entry = pushChat({ user: msg })
  loading.value = true
  try {
    const res = await axios.post('/chatbot', { message: msg })
    const d = res.data?.data || {}
    entry.bot = d.message || d.bot_response || 'Tidak ada respon.'
    if (d.type === 'redirect' && d.url) setTimeout(() => goTo(d.url), 1200)
  } catch {
    entry.bot = 'Gagal terhubung. Coba lagi sebentar.'
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

const onEnter = (e) => {
  if (e.isComposing) return   // jangan kirim saat keyboard IME masih menyusun kata
  sendMessage()
}

/* ════════════════════════════════
   CHATBOT – FOTO
════════════════════════════════ */
const revokeUrl = (url) => { URL.revokeObjectURL(url); previewUrls.delete(url) }

const handleFileChange = (e) => {
  const picked = Array.from(e.target.files || []).filter(f => f.type.startsWith('image/'))
  e.target.value = ''   // reset supaya file yang sama bisa dipilih lagi
  if (!picked.length) return

  const room = MAX_FILES - imageFiles.value.length
  fileNotice.value = picked.length > room ? `Maksimal ${MAX_FILES} foto sekali kirim.` : ''

  picked.slice(0, Math.max(room, 0)).forEach(file => {
    const url = URL.createObjectURL(file)
    previewUrls.add(url)
    imageFiles.value.push(file)
    imagePreviews.value.push(url)
  })
}

const removeSelected = (index) => {
  revokeUrl(imagePreviews.value[index])
  imageFiles.value.splice(index, 1)
  imagePreviews.value.splice(index, 1)
  fileNotice.value = ''
}

const clearSelection = () => {
  imagePreviews.value.forEach(revokeUrl)
  imageFiles.value = []
  imagePreviews.value = []
  fileNotice.value = ''
}

// Perkecil foto sebelum upload → upload & inferensi jauh lebih cepat
const compressImage = (file) => new Promise((resolve) => {
  if (file.type === 'image/gif') return resolve(file)
  const url = URL.createObjectURL(file)
  const img = new Image()
  img.onload = () => {
    URL.revokeObjectURL(url)
    const scale = Math.min(1, MAX_IMAGE_DIM / Math.max(img.width, img.height))
    if (scale === 1 && file.size < 1_000_000) return resolve(file)
    const canvas = document.createElement('canvas')
    canvas.width = Math.round(img.width * scale)
    canvas.height = Math.round(img.height * scale)
    canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height)
    canvas.toBlob(blob => {
      if (!blob) return resolve(file)
      const name = file.name.replace(/\.[^.]+$/, '') + '.jpg'
      resolve(new File([blob], name, { type: 'image/jpeg' }))
    }, 'image/jpeg', 0.85)
  }
  img.onerror = () => { URL.revokeObjectURL(url); resolve(file) }   // format tak didukung → kirim apa adanya
  img.src = url
})

const sendImage = async () => {
  if (!imageFiles.value.length || loading.value) return

  const files = imageFiles.value
  const previews = imagePreviews.value
  imageFiles.value = []
  imagePreviews.value = []
  fileNotice.value = ''

  const entry = pushChat({ userImages: previews })
  loading.value = true

  try {
    const compressed = await Promise.all(files.map(compressImage))
    const fd = new FormData()
    compressed.forEach(f => fd.append('files[]', f))

    const res = await axios.post('/chatbot/images', fd)
    if (res.data?.status !== 'success') {
      entry.bot = 'Gagal memproses gambar. Silakan coba kembali.'
      return
    }

    const threshold = Number(res.data.threshold ?? DEFAULT_THRESHOLD)
    const predictions = (res.data.data || []).map((p, i) => {
      const confidence = Math.round(Number(p.confidence) || 0)
      return {
        label: p.predicted_label,
        confidence,
        accepted: typeof p.is_accepted === 'boolean' ? p.is_accepted : confidence >= threshold,
        image: previews[i] ?? null,
      }
    })

    // Satu chip per bahan unik; yang lolos ambang otomatis terpilih
    const options = [...new Set(predictions.map(p => p.label))]
    const selected = [...new Set(predictions.filter(p => p.accepted).map(p => p.label))]
    entry.result = { predictions, threshold, options, selected }

    if (selected.length) {
      entry.bot = `Aku mengenali ${selected.length} bahan. Hapus yang keliru, lalu cari resepnya.`
    } else {
      const highest = predictions.length ? Math.max(...predictions.map(p => p.confidence)) : 0
      entry.bot = `Bahan belum bisa dikenali dengan yakin (confidence tertinggi ${highest}%). ` +
        `Coba foto yang lebih terang dan fokus ke satu bahan, atau pilih bahannya secara manual di bawah.`
    }
  } catch {
    entry.bot = 'Gagal memproses gambar. Periksa koneksi ke server.'
  } finally {
    loading.value = false
    scrollToBottom()
  }
}

const toggleIngredient = (entry, label) => {
  const sel = entry.result.selected
  entry.result.selected = sel.includes(label) ? sel.filter(l => l !== label) : [...sel, label]
}

// DIUBAH: setelah "Cari resep" → bot konfirmasi dulu, kartu dikunci, lalu pindah ke hasil
const searchRecipes = (entry) => {
  const bahan = entry.result?.selected || []
  if (!bahan.length || entry.result?.rejected || entry.result?.searched) return
  entry.result.searched = true

  const daftar = bahan.map(formatLabel).join(', ')
  pushChat({ bot: `Oke, sedang mencarikan resep dengan bahan: ${daftar}... 🔍` })

  // goTo juga menangani kasus sudah berada di halaman /resepcari
  const url = '/resepcari?' + new URLSearchParams({ cari_bahan: bahan.join(',') }).toString()
  setTimeout(() => goTo(url), 1000)
}

// BARU: tolak hasil deteksi (tebakan salah) → kartu dikunci & bot minta foto ulang
const rejectResult = (entry) => {
  if (!entry.result || entry.result.rejected) return
  entry.result.rejected = true
  pushChat({
    bot: 'Oke, hasil deteksi dicancel. Coba kirim foto lain yang lebih terang dan fokus ke satu bahan, ' +
         'atau ketik nama bahannya langsung, misalnya "aku punya telur dan ayam". 📷',
  })
}

// BARU: batalkan penolakan (kalau tidak sengaja menekan Tolak)
const undoReject = (entry) => {
  if (entry.result) entry.result.rejected = false
}
</script>

<template>
  <div class="shell">

    <!-- ═══ NAVBAR ═══ -->
    <nav class="navbar" :class="{ 'navbar--raised': scrolled }">
      <div class="nav-inner">

        <Link href="/" class="nav-logo" aria-label="Resepin Aja – Beranda">
          <div class="logo-icon">
            <img src="../../../public/assets/Logo.png" width="30" height="30" alt="" />
          </div>
          <span class="logo-text">Resepin<em>Aja</em></span>
        </Link>

        <div class="nav-search"><Searchbar /></div>

        <div class="nav-right">
          <Link href="/" class="nav-link">Beranda</Link>
          <Link href="/resepcari" class="nav-link">Resep</Link>

          <template v-if="userData">
            <Link href="/tambahresep" class="btn-primary btn-sm">
              <i class="bi bi-plus-lg"></i> Tambah
            </Link>
            <div class="dropdown">
              <button class="nav-user dropdown-toggle" data-bs-toggle="dropdown" aria-label="Menu akun">
                <div class="user-ava">{{ userData.username?.charAt(0)?.toUpperCase() }}</div>
                <span class="user-name">{{ userData.username }}</span>
                <i class="bi bi-chevron-down"></i>
              </button>
              <div class="dropdown-menu dropdown-menu-end ra-dropdown" data-lenis-prevent>
                <Link :href="`/profil/${userData.id_user}`" class="dd-item">
                  <i class="bi bi-person-circle dd-ic"></i> Profil Saya
                </Link>
                <Link :href="`/tersimpanresep/${userData.id_user}`" class="dd-item">
                  <i class="bi bi-bookmark-heart dd-ic"></i> Tersimpan
                </Link>
                <Link href="/tambahresep" class="dd-item">
                  <i class="bi bi-plus-circle dd-ic"></i> Tambah Resep
                </Link>
                <div class="dd-sep"></div>
                <button class="dd-item dd-item--danger" data-bs-toggle="modal" data-bs-target="#LogoutPanel">
                  <i class="bi bi-box-arrow-right dd-ic"></i> Keluar
                </button>
              </div>
            </div>
          </template>
          <template v-else>
            <button class="btn-primary btn-sm" data-bs-toggle="modal" data-bs-target="#LoginPanel">
              <i class="bi bi-person"></i> Masuk
            </button>
          </template>

          <button class="theme-toggle desktop-theme-toggle" @click="toggleTheme"
            :aria-label="isDark ? 'Aktifkan tema putih' : 'Aktifkan tema hitam'"
            :title="isDark ? 'Tema putih' : 'Tema hitam'">
            <i class="bi" :class="isDark ? 'bi-sun-fill' : 'bi-moon-fill'"></i>
          </button>
        </div>

        <!-- Hamburger -->
        <button class="hamburger" @click="mobileMenuOpen = !mobileMenuOpen"
          :aria-label="mobileMenuOpen ? 'Tutup menu' : 'Buka menu'" :aria-expanded="mobileMenuOpen">
          <i class="bi" :class="mobileMenuOpen ? 'bi-x-lg' : 'bi-list'"></i>
        </button>
      </div>

      <!-- Mobile Menu -->
      <transition name="slide-down">
        <div v-if="mobileMenuOpen" class="mobile-menu" data-lenis-prevent>
          <div class="mobile-search"><Searchbar /></div>
          <Link href="/" class="mob-item">Beranda</Link>
          <Link href="/resepcari" class="mob-item">Resep</Link>
          <template v-if="userData">
            <Link href="/tambahresep" class="mob-item"><i class="bi bi-plus-lg"></i> Tambah Resep</Link>
            <Link :href="`/profil/${userData.id_user}`" class="mob-item"><i class="bi bi-person-circle"></i> Profil</Link>
            <Link :href="`/tersimpanresep/${userData.id_user}`" class="mob-item"><i class="bi bi-bookmark-heart"></i> Tersimpan</Link>
            <button class="mob-item mob-item--danger" data-bs-toggle="modal" data-bs-target="#LogoutPanel" @click="mobileMenuOpen=false"><i class="bi bi-box-arrow-right"></i> Keluar</button>
          </template>
          <template v-else>
            <button class="mob-item mob-item--cta" data-bs-toggle="modal" data-bs-target="#LoginPanel" @click="mobileMenuOpen=false">Masuk / Daftar</button>
          </template>
          <div class="mob-theme-row">
            <span class="mob-theme-label">Mode Tampilan</span>
            <button class="theme-toggle" @click="toggleTheme">
              <i class="bi" :class="isDark ? 'bi-sun-fill' : 'bi-moon-fill'"></i>
              {{ isDark ? 'Light Mode' : 'Dark Mode' }}
            </button>
          </div>
        </div>
      </transition>
    </nav>

    <!-- ═══ CONTENT ═══ -->
    <main class="page-main"><slot /></main>

    <!-- Modals -->
    <Logout v-if="userData" />
    <template v-else><Login /><Register /></template>

    <!-- ═══ CHATBOT ═══ -->
    <div class="cb-wrap">
      <transition name="cb-pop">
        <div v-if="isOpen" class="cb-panel" role="dialog" aria-label="Asisten Resepin">
          <div class="cb-head">
            <div class="cb-head-info">
              <div class="cb-orb"><i class="bi bi-stars"></i></div>
              <div>
                <p class="cb-title">Asisten Resepin</p>
                <p class="cb-sub">Tanya resep atau kirim foto bahan</p>
              </div>
            </div>
            <button @click="toggleChat" class="cb-x" aria-label="Tutup chat"><i class="bi bi-x-lg"></i></button>
          </div>

          <div ref="messagesEl" class="cb-messages" data-lenis-prevent aria-live="polite">
            <!-- Empty state + quick reply -->
            <div v-if="!chats.length" class="cb-empty">
              <i class="bi bi-chat-heart"></i>
              <p>Halo! Mau masak apa hari ini? 🍳</p>
              <div class="cb-quick">
                <button v-for="q in quickReplies" :key="q" type="button" class="cb-quick-btn" @click="sendMessage(q)">
                  {{ q }}
                </button>
                <button type="button" class="cb-quick-btn cb-quick-btn--accent" @click="galleryInput?.click()">
                  <i class="bi bi-camera"></i> Foto bahan
                </button>
              </div>
            </div>

            <div v-for="(c, i) in chats" :key="i" class="cb-pair">
              <div v-if="c.user || c.userImages?.length" class="bubble bubble-you">
                <span v-if="c.user" class="bubble-text">{{ c.user }}</span>
                <div v-if="c.userImages?.length" class="cb-chat-images" :class="{ 'is-single': c.userImages.length === 1 }">
                  <img v-for="(image, imageIndex) in c.userImages" :key="imageIndex"
                    :src="image" :alt="`Foto bahan ${imageIndex + 1}`" class="cb-chat-image" />
                </div>
              </div>

              <div class="bubble bubble-bot" :class="{ 'has-result': c.result }">
                <span v-if="c.bot === null" class="typing" aria-label="Sedang mengetik"><span></span><span></span><span></span></span>
                <span v-else class="bubble-text">{{ c.bot }}</span>

                <!-- Kartu hasil deteksi CNN -->
                <div v-if="c.result" class="cb-result" :class="{ 'is-rejected-card': c.result.rejected }">
                  <div class="cb-pred-list">
                    <div v-for="(p, pi) in c.result.predictions" :key="pi"
                      class="cb-pred" :class="{ 'is-rejected': !p.accepted }">
                      <img v-if="p.image" :src="p.image" alt="" class="cb-pred-img" />
                      <div class="cb-pred-body">
                        <div class="cb-pred-top">
                          <span class="cb-pred-label">{{ formatLabel(p.label) }}</span>
                          <span class="cb-pred-conf">{{ p.confidence }}%</span>
                        </div>
                        <div class="cb-bar" :title="`Ambang ${c.result.threshold}%`">
                          <span class="cb-bar-fill" :style="{ width: Math.min(p.confidence, 100) + '%' }"></span>
                          <i class="cb-bar-mark" :style="{ left: c.result.threshold + '%' }"></i>
                        </div>
                        <small v-if="!p.accepted" class="cb-pred-note">Di bawah ambang {{ c.result.threshold }}%</small>
                      </div>
                    </div>
                  </div>

                  <div v-if="c.result.options.length" class="cb-chips">
                    <button v-for="opt in c.result.options" :key="opt" type="button"
                      class="cb-chip" :class="{ 'is-on': c.result.selected.includes(opt) }"
                      :aria-pressed="c.result.selected.includes(opt)"
                      :disabled="c.result.rejected || c.result.searched"
                      @click="toggleIngredient(c, opt)">
                      <i class="bi" :class="c.result.selected.includes(opt) ? 'bi-check-lg' : 'bi-plus-lg'"></i>
                      {{ formatLabel(opt) }}
                    </button>
                  </div>

                  <!-- BARU: Tolak + Cari resep berdampingan -->
                  <div v-if="c.result.searched" class="cb-rejected-note cb-searched-note">
                    <span><i class="bi bi-search"></i> Resep sedang dicari</span>
                  </div>
                  <div v-else-if="!c.result.rejected" class="cb-result-actions">
                    <button type="button" class="cb-reject-btn" @click="rejectResult(c)"
                      aria-label="Cancel hasil deteksi">
                      <i class="bi bi-x-lg"></i> Cancel
                    </button>
                    <button type="button" class="cb-search-btn"
                      :disabled="!c.result.selected.length" @click="searchRecipes(c)">
                      Cari resep<template v-if="c.result.selected.length"> ({{ c.result.selected.length }} bahan)</template>
                      <i class="bi bi-arrow-right"></i>
                    </button>
                  </div>
                  <div v-else class="cb-rejected-note">
                    <span><i class="bi bi-x-circle"></i> Hasil deteksi dicancel</span>
                    <button type="button" class="cb-undo-btn" @click="undoReject(c)">Batalkan</button>
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div class="cb-foot">
            <div class="cb-input-row">
              <input v-model="message" @keydown.enter="onEnter" placeholder="Tanya resep..."
                class="cb-input" aria-label="Pesan untuk asisten" />
              <button @click="sendMessage()" :disabled="loading || !message.trim()" class="cb-send" aria-label="Kirim pesan">
                <i class="bi bi-send-fill"></i>
              </button>
            </div>

            <div v-if="imagePreviews.length" class="cb-selected-images">
              <div class="cb-selected-heading">
                <span>{{ imagePreviews.length }} foto siap dikirim</span>
                <button type="button" class="cb-clear-images" @click="clearSelection">Hapus semua</button>
              </div>
              <div class="cb-preview-list" data-lenis-prevent>
                <div v-for="(image, index) in imagePreviews" :key="image" class="cb-preview-item">
                  <img :src="image" :alt="`Preview foto ${index + 1}`" class="cb-preview-image" />
                  <button type="button" class="cb-preview-x" :aria-label="`Hapus foto ${index + 1}`" @click="removeSelected(index)">
                    <i class="bi bi-x"></i>
                  </button>
                </div>
              </div>
              <p v-if="fileNotice" class="cb-notice">{{ fileNotice }}</p>
            </div>

            <div class="cb-imgrow">
              <div class="cb-imgpick">
                <label class="cb-imglabel">
                  <i class="bi bi-image"></i>
                  <span>Galeri</span>
                  <input ref="galleryInput" type="file" multiple accept="image/*" @change="handleFileChange" class="d-none" />
                </label>
                <!-- <label class="cb-imglabel">
                  <i class="bi bi-camera"></i>
                  <span>Kamera</span>
                  <input ref="cameraInput" type="file" accept="image/*" capture="environment" @change="handleFileChange" class="d-none" />
                </label> -->
              </div>
              <button v-if="imageFiles.length" @click="sendImage" class="cb-imgbtn" :disabled="loading">
                {{ loading ? 'Memproses...' : 'Kirim foto' }} <i class="bi bi-arrow-right"></i>
              </button>
            </div>
          </div>
        </div>
      </transition>

      <button class="cb-fab" @click="toggleChat" :class="{ 'is-open': isOpen }"
        :aria-label="isOpen ? 'Tutup asisten' : 'Buka asisten resep'" :aria-expanded="isOpen">
        <i class="bi" :class="isOpen ? 'bi-x-lg' : 'bi-stars'"></i>
      </button>
    </div>

    <!-- ═══ FOOTER ═══ -->
    <footer class="site-footer">
      <div class="footer-inner">
        <div class="footer-brand">
          <img src="../../../public/assets/Logo.png" width="38" height="38" alt="" />
          <div>
            <div class="footer-name">Resepin<em>Aja</em></div>
            <div class="footer-time">{{ currentTime }} WIB</div>
            <div class="footer-copy">© {{ year }} Ger Ger Jeger. Inc</div>
          </div>
        </div>
        <div class="footer-links">
          <Link href="/" class="footer-link">Beranda</Link>
          <Link href="/resepcari" class="footer-link">Resep</Link>
          <Link v-if="userData" href="/tambahresep" class="footer-link">Tambah Resep</Link>
          <button v-else type="button" class="footer-link" data-bs-toggle="modal" data-bs-target="#LoginPanel">Tambah Resep</button>
        </div>
        <div v-if="socials.length" class="footer-socials">
          <a v-for="s in socials" :key="s.icon" :href="s.url" target="_blank" rel="noopener"
            class="soc-btn" :aria-label="s.label">
            <i class="bi" :class="`bi-${s.icon}`"></i>
          </a>
        </div>
      </div>
    </footer>
  </div>
</template>

<style>
/* ════════════════════════════════
   GLOBAL THEME VARIABLES
════════════════════════════════ */
/* Tip: pindahkan font ini ke <link> di app.blade.php agar tidak memblokir render */
@import url('https://fonts.googleapis.com/css2?family=Playfair+Display:ital,wght@0,700;0,900;1,600&family=Outfit:wght@300;400;500;600;700&display=swap');

*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

/* ── BLACK & WHITE THEME ── */
:root, [data-theme="dark"] {
  color-scheme: dark;
  --bg:         #090909;
  --bg2:        #141414;
  --bg3:        #202020;
  --bg4:        #2b2b2b;
  --border:     rgba(255,255,255,0.10);
  --border2:    rgba(255,255,255,0.18);
  --text:       #f5f5f5;
  --text2:      rgba(255,255,255,0.72);
  --text3:      rgba(255,255,255,0.46);
  --text4:      rgba(255,255,255,0.28);
  --gold:       #f2f2f2;
  --accent-text: #090909;
  --gold-light: #ffffff;
  --gold-bg:    rgba(255,255,255,0.09);
  --gold-bd:    rgba(255,255,255,0.24);
  --danger:     #d0d0d0;
  --danger-bg:  rgba(255,255,255,0.08);
  --success:    #eeeeee;
  --nav-bg:     rgba(9,9,9,0.78);
  --nav-raised: rgba(9,9,9,0.97);
  --footer-bg:  #050505;
  --shadow:     0 4px 24px rgba(0,0,0,0.40);
  --shadow-lg:  0 12px 48px rgba(0,0,0,0.58);
  --radius:     14px;
  --radius-lg:  20px;
  --radius-xl:  28px;
}

/* ── WHITE THEME ── */
[data-theme="light"] {
  color-scheme: light;
  --bg:         #ffffff;
  --bg2:        #f7f7f7;
  --bg3:        #eeeeee;
  --bg4:        #e4e4e4;
  --border:     rgba(0,0,0,0.10);
  --border2:    rgba(0,0,0,0.20);
  --text:       #101010;
  --text2:      rgba(0,0,0,0.72);
  --text3:      rgba(0,0,0,0.48);
  --text4:      rgba(0,0,0,0.28);
  --gold:       #111111;
  --accent-text: #ffffff;
  --gold-light: #333333;
  --gold-bg:    rgba(0,0,0,0.06);
  --gold-bd:    rgba(0,0,0,0.20);
  --danger:     #333333;
  --danger-bg:  rgba(0,0,0,0.06);
  --success:    #222222;
  --nav-bg:     rgba(255,255,255,0.82);
  --nav-raised: rgba(255,255,255,0.98);
  --footer-bg:  #eeeeee;
  --shadow:     0 4px 24px rgba(0,0,0,0.08);
  --shadow-lg:  0 12px 48px rgba(0,0,0,0.14);
}

/* ── Sinkronkan variabel Bootstrap dengan tema ── */
[data-theme] {
  --bs-body-bg: var(--bg);
  --bs-body-color: var(--text);
  --bs-emphasis-color: var(--text);
  --bs-secondary-color: var(--text3);
  --bs-secondary-bg: var(--bg3);
  --bs-tertiary-bg: var(--bg2);
  --bs-border-color: var(--border2);
  --bs-heading-color: var(--text);
  --bs-link-color: var(--text);
  --bs-link-hover-color: var(--text2);
}

html, body { height: 100%; }
body {
  background: var(--bg);
  color: var(--text);
  font-family: 'Outfit', sans-serif;
  font-size: 15px;
  line-height: 1.6;
  transition: background 0.3s, color 0.3s;
}
a { color: inherit; text-decoration: none; }

button, input, textarea, select { font: inherit; }
::selection { background: var(--text); color: var(--bg); }
button:focus-visible, a:focus-visible, input:focus-visible,
textarea:focus-visible, select:focus-visible {
  outline: 2px solid var(--text);
  outline-offset: 2px;
}

input:-webkit-autofill, textarea:-webkit-autofill, select:-webkit-autofill {
  -webkit-text-fill-color: var(--text);
  -webkit-box-shadow: 0 0 0 1000px var(--bg3) inset;
  caret-color: var(--text);
  transition: background-color 9999s ease-out 0s;
}

/* Scrollbar */
html { scrollbar-color: var(--border2) transparent; }
::-webkit-scrollbar { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: transparent; }
::-webkit-scrollbar-thumb { background: var(--border2); border-radius: 4px; }

/* Hormati preferensi "kurangi animasi" */
@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation-duration: 0.01ms !important; transition-duration: 0.01ms !important; }
}

/* ════════════════════════════════
   BOOTSTRAP OVERRIDES
════════════════════════════════ */
.modal-content {
  background: var(--bg2); color: var(--text);
  border: 1px solid var(--border2); border-radius: var(--radius-lg);
  box-shadow: var(--shadow-lg);
}
.modal-header, .modal-footer { border-color: var(--border); }
.modal-title { color: var(--text); }
.modal-backdrop.show { opacity: 0.7; }
[data-theme="dark"] .btn-close { filter: invert(1) grayscale(100%) brightness(200%); }

.form-control, .form-select {
  background-color: var(--bg3); color: var(--text); border-color: var(--border);
}
.form-control:focus, .form-select:focus {
  background-color: var(--bg2); color: var(--text);
  border-color: var(--gold); box-shadow: 0 0 0 3px var(--gold-bg);
}
.form-control::placeholder { color: var(--text4); }
.form-control:disabled, .form-select:disabled { background-color: var(--bg4); color: var(--text3); }
.form-label, .form-check-label { color: var(--text2); }
.form-check-input { background-color: var(--bg3); border-color: var(--border2); }
.form-check-input:checked { background-color: var(--gold); border-color: var(--gold); }
.input-group-text { background: var(--bg4); color: var(--text2); border-color: var(--border); }

.dropdown-menu {
  --bs-dropdown-bg: var(--bg2);
  --bs-dropdown-color: var(--text2);
  --bs-dropdown-border-color: var(--border2);
  --bs-dropdown-link-color: var(--text2);
  --bs-dropdown-link-hover-color: var(--text);
  --bs-dropdown-link-hover-bg: var(--bg3);
  --bs-dropdown-divider-bg: var(--border);
}
.text-muted { color: var(--text3) !important; }
.alert { border-color: var(--border2); }

/* ════════════════════════════════
   SHARED UTILITIES
════════════════════════════════ */
.tag {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.08em;
  padding: 5px 13px; border-radius: 50px;
}
.tag-gold { background: var(--gold-bg); color: var(--gold); border: 1px solid var(--gold-bd); }
.tag-fire { background: var(--gold-bg); color: var(--text2); border: 1px solid var(--border2); }

.btn-primary {
  display: inline-flex; align-items: center; gap: 7px;
  font-size: 14px; font-weight: 600; background: var(--gold); color: var(--accent-text);
  border: none; padding: 10px 22px; border-radius: 50px; cursor: pointer;
  text-decoration: none; transition: all 0.2s; white-space: nowrap;
  --bs-btn-bg: var(--gold); --bs-btn-color: var(--accent-text); --bs-btn-border-color: transparent;
  --bs-btn-hover-bg: var(--gold-light); --bs-btn-hover-color: var(--accent-text); --bs-btn-hover-border-color: transparent;
  --bs-btn-active-bg: var(--gold-light); --bs-btn-active-color: var(--accent-text); --bs-btn-active-border-color: transparent;
  --bs-btn-disabled-bg: var(--gold); --bs-btn-disabled-color: var(--accent-text); --bs-btn-disabled-border-color: transparent;
  --bs-btn-focus-shadow-rgb: 128,128,128;
}
.btn-primary:hover { background: var(--gold-light); color: var(--accent-text); transform: translateY(-1px); box-shadow: var(--shadow); }
.btn-primary:disabled { opacity: 0.45; cursor: not-allowed; transform: none; box-shadow: none; }
.btn-sm { padding: 8px 18px; font-size: 13px; }

.section-title {
  font-family: 'Playfair Display', serif;
  font-size: clamp(1.7rem, 3vw, 2.6rem); font-weight: 700;
  color: var(--text); line-height: 1.2;
}
.section-title em { color: var(--gold); font-style: italic; }

.resep-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(270px, 1fr));
  gap: 20px;
}

.card-base {
  background: var(--bg2); border: 1px solid var(--border);
  border-radius: var(--radius-lg); padding: 22px;
  transition: border-color 0.2s, box-shadow 0.2s;
}
.card-base:hover { border-color: var(--border2); box-shadow: var(--shadow); }

.field-label {
  font-size: 11px; font-weight: 700; text-transform: uppercase;
  letter-spacing: 0.07em; color: var(--text3); display: flex; align-items: center; gap: 6px;
}
.field-input, .field-select, .field-textarea {
  width: 100%; background: var(--bg3); border: 1px solid var(--border);
  border-radius: 10px; padding: 11px 14px; font-size: 14px; color: var(--text);
  outline: none; transition: border-color 0.15s, background 0.15s;
  font-family: 'Outfit', sans-serif;
}
.field-input:focus, .field-select:focus, .field-textarea:focus {
  border-color: var(--gold); background: var(--bg2);
}
.field-input::placeholder, .field-textarea::placeholder { color: var(--text4); }
.field-textarea { resize: vertical; }
.field-select option { background: var(--bg2); color: var(--text); }

.del-btn {
  width: 36px; height: 36px; border-radius: 9px; flex-shrink: 0;
  background: var(--danger-bg); border: 1px solid var(--border2);
  color: var(--danger); cursor: pointer; transition: all 0.15s;
  display: flex; align-items: center; justify-content: center; font-size: 15px;
}
.del-btn:hover { background: var(--bg4); }
.del-btn:disabled { opacity: 0.3; cursor: not-allowed; }

.add-btn {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 600;
  background: var(--gold-bg); color: var(--gold); border: 1px solid var(--gold-bd);
  padding: 7px 14px; border-radius: 8px; cursor: pointer; transition: all 0.15s;
}
.add-btn:hover { background: var(--gold-bd); }

.empty-state { text-align: center; padding: 80px 24px; color: var(--text3); }
.empty-state i { font-size: 52px; display: block; margin-bottom: 14px; color: var(--gold); opacity: 0.3; }
.empty-state h3 { font-family: 'Playfair Display', serif; font-size: 1.5rem; color: var(--text2); margin-bottom: 8px; }
.empty-state p { font-size: 14px; }
</style>

<style scoped>
/* ════════════════════════════════
   NAVBAR
════════════════════════════════ */
.shell { min-height: 100vh; display: flex; flex-direction: column; }

.navbar {
  position: fixed; top: 0; left: 0; right: 0; z-index: 1000;
  display: block; padding: 0;
  background: var(--nav-bg);
  backdrop-filter: blur(20px) saturate(160%);
  border-bottom: 1px solid var(--border);
  transition: background 0.3s, border-color 0.3s;
}
.navbar--raised { background: var(--nav-raised); box-shadow: var(--shadow); }
.nav-inner {
  max-width: 100%; padding: 0 32px; height: 66px;
  display: flex; align-items: center; gap: 16px;
}
.nav-logo { display: flex; align-items: center; gap: 10px; flex-shrink: 0; }
.logo-icon {
  width: 38px; height: 38px; border-radius: 11px;
  background: var(--gold); display: flex; align-items: center; justify-content: center;
  overflow: hidden;
}
.logo-text { font-family: 'Playfair Display', serif; font-size: 21px; font-weight: 700; color: var(--text); }
.logo-text em { color: var(--gold); font-style: italic; }
.nav-search { flex: 1; max-width: 500px; }
.nav-right { display: flex; align-items: center; gap: 6px; flex-shrink: 0; }
.nav-link {
  font-size: 14px; font-weight: 500; color: var(--text2);
  padding: 7px 13px; border-radius: 8px; transition: all 0.15s;
}
.nav-link:hover { color: var(--text); background: var(--bg3); }

.nav-user {
  display: flex; align-items: center; gap: 8px;
  font-size: 14px; font-weight: 500; color: var(--text2);
  background: var(--bg3); border: 1px solid var(--border);
  padding: 5px 12px 5px 5px; border-radius: 50px; cursor: pointer; transition: all 0.15s;
}
.nav-user:hover, .nav-user[aria-expanded="true"] { border-color: var(--border2); color: var(--text); }
.nav-user.dropdown-toggle::after { display: none; }
.nav-user .bi-chevron-down { font-size: 11px; opacity: 0.55; }
.user-ava {
  width: 30px; height: 30px; border-radius: 50%;
  background: var(--gold-bg); border: 1.5px solid var(--gold);
  display: flex; align-items: center; justify-content: center;
  font-size: 13px; font-weight: 700; color: var(--gold);
}
.user-name { max-width: 100px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

.ra-dropdown {
  background: var(--bg2); border: 1px solid var(--border2);
  border-radius: 14px; box-shadow: var(--shadow-lg);
  padding: 6px; min-width: 200px; margin-top: 8px;
}
.dd-item {
  display: flex; align-items: center; gap: 10px; width: 100%;
  font-size: 13px; font-weight: 500; color: var(--text2);
  padding: 9px 12px; border-radius: 9px; background: none; border: none;
  cursor: pointer; text-decoration: none; transition: all 0.15s;
}
.dd-item:hover { background: var(--bg3); color: var(--text); }
.dd-item--danger { color: var(--danger); }
.dd-item--danger:hover { background: var(--danger-bg); }
.dd-ic { font-size: 16px; color: var(--gold); }
.dd-item--danger .dd-ic { color: var(--danger); }
.dd-sep { height: 1px; background: var(--border); margin: 5px 0; }

.theme-toggle {
  display: flex; align-items: center; gap: 7px;
  width: 38px; height: 38px; border-radius: 50%;
  background: var(--bg3); border: 1px solid var(--border);
  color: var(--gold); font-size: 16px; cursor: pointer;
  justify-content: center; transition: all 0.18s; flex-shrink: 0;
}
.theme-toggle:hover { background: var(--gold-bg); border-color: var(--gold-bd); }

.hamburger {
  display: none; background: none; border: none; color: var(--text);
  font-size: 22px; cursor: pointer; padding: 4px; margin-left: auto;
}

.mobile-menu {
  background: var(--bg2); border-top: 1px solid var(--border);
  padding: 16px 24px 24px; display: flex; flex-direction: column; gap: 4px;
}
.mobile-search { margin-bottom: 12px; }
.mob-item {
  display: flex; align-items: center; gap: 10px;
  padding: 11px 14px; border-radius: 10px; font-size: 14px; font-weight: 500;
  color: var(--text2); background: none; border: none; cursor: pointer;
  text-decoration: none; transition: all 0.15s;
}
.mob-item:hover { background: var(--bg3); color: var(--text); }
.mob-item--danger { color: var(--danger); }
.mob-item--cta { background: var(--gold); color: var(--accent-text); border-radius: 50px; justify-content: center; margin-top: 8px; font-weight: 600; }
.mob-theme-row {
  display: flex; align-items: center; justify-content: space-between;
  padding: 12px 14px; border-top: 1px solid var(--border); margin-top: 8px;
}
.mob-theme-label { font-size: 13px; color: var(--text3); }
.mob-theme-row .theme-toggle { width: auto; height: auto; border-radius: 50px; padding: 7px 16px; gap: 8px; font-size: 13px; font-weight: 600; }

.slide-down-enter-active, .slide-down-leave-active { transition: all 0.25s ease; }
.slide-down-enter-from, .slide-down-leave-to { opacity: 0; transform: translateY(-10px); }

/* ════════════════════════════════
   MAIN
════════════════════════════════ */
.page-main { flex: 1; padding-top: 66px; max-width: 100%; width: 100%; }

/* ════════════════════════════════
   CHATBOT
════════════════════════════════ */
.cb-wrap {
  position: fixed; bottom: 24px; right: 24px; z-index: 9999;
  display: flex; flex-direction: column; align-items: flex-end; gap: 12px;
}
.cb-fab {
  width: 54px; height: 54px; border-radius: 50%;
  background: var(--gold); border: none; color: var(--accent-text);
  font-size: 22px; cursor: pointer; display: flex; align-items: center; justify-content: center;
  box-shadow: var(--shadow); transition: all 0.2s;
}
.cb-fab:hover { transform: scale(1.08); }
.cb-fab.is-open { background: var(--bg3); color: var(--text); }

.cb-panel {
  width: min(380px, calc(100vw - 32px));
  background: var(--bg2); border: 1px solid var(--border2);
  border-radius: 20px; overflow: hidden; box-shadow: var(--shadow-lg);
  display: flex; flex-direction: column;
}
.cb-head {
  background: var(--bg3); padding: 13px 15px;
  display: flex; align-items: center; justify-content: space-between;
  border-bottom: 1px solid var(--border);
}
.cb-head-info { display: flex; align-items: center; gap: 11px; }
.cb-orb {
  width: 36px; height: 36px; border-radius: 50%;
  background: var(--gold-bg); border: 1.5px solid var(--gold);
  display: flex; align-items: center; justify-content: center; color: var(--gold); font-size: 17px;
}
.cb-title { font-size: 13px; font-weight: 600; color: var(--text); }
.cb-sub { font-size: 11px; color: var(--text3); }
.cb-x {
  width: 30px; height: 30px; border-radius: 8px;
  background: var(--bg4); border: none; color: var(--text2); font-size: 13px;
  cursor: pointer; display: flex; align-items: center; justify-content: center; transition: all 0.15s;
}
.cb-x:hover { background: var(--border2); color: var(--text); }

.cb-messages {
  height: min(360px, 50vh); overflow-y: auto; padding: 14px;
  background: var(--bg); display: flex; flex-direction: column; gap: 10px;
}
.cb-empty { text-align: center; padding: 26px 0 8px; color: var(--text3); }
.cb-empty > i { font-size: 34px; display: block; margin-bottom: 9px; color: var(--gold); opacity: 0.4; }
.cb-empty p { font-size: 13px; }
.cb-quick { display: flex; flex-wrap: wrap; justify-content: center; gap: 7px; margin-top: 16px; }
.cb-quick-btn {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 12px; font-weight: 500; color: var(--text2);
  background: var(--bg3); border: 1px solid var(--border);
  padding: 6px 12px; border-radius: 50px; cursor: pointer; transition: all 0.15s;
}
.cb-quick-btn:hover { border-color: var(--border2); color: var(--text); }
.cb-quick-btn--accent { background: var(--gold); color: var(--accent-text); border-color: transparent; }
.cb-quick-btn--accent:hover { background: var(--gold-light); color: var(--accent-text); }

.cb-pair { display: flex; flex-direction: column; gap: 6px; }
.bubble { max-width: 87%; padding: 9px 13px; border-radius: 13px; font-size: 13px; line-height: 1.55; }
.bubble-text { white-space: pre-line; overflow-wrap: anywhere; }
.bubble-you {
  align-self: flex-end; background: var(--gold-bg);
  border: 1px solid var(--gold-bd); color: var(--text); border-bottom-right-radius: 4px;
}
.bubble-bot {
  align-self: flex-start; background: var(--bg3);
  border: 1px solid var(--border); color: var(--text2); border-bottom-left-radius: 4px;
}
.bubble-bot.has-result { max-width: 100%; width: 100%; }

.cb-chat-images {
  display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px; min-width: 150px; max-width: 230px;
}
.cb-chat-images.is-single { grid-template-columns: 1fr; min-width: 0; max-width: 180px; }
.cb-chat-image {
  display: block; width: 100%; height: 105px; object-fit: cover;
  border-radius: 9px; border: 1px solid var(--gold-bd);
}

/* ── Kartu hasil deteksi ── */
.cb-result { display: flex; flex-direction: column; gap: 10px; margin-top: 10px; }
.cb-pred-list { display: flex; flex-direction: column; gap: 7px; }
.cb-pred {
  display: flex; align-items: center; gap: 10px;
  padding: 7px; border-radius: 10px; background: var(--bg2); border: 1px solid var(--border);
}
.cb-pred.is-rejected { opacity: 0.55; }
.cb-pred-img { width: 42px; height: 42px; border-radius: 8px; object-fit: cover; flex-shrink: 0; }
.cb-pred-body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 4px; }
.cb-pred-top { display: flex; justify-content: space-between; gap: 8px; }
.cb-pred-label { font-weight: 600; color: var(--text); text-transform: capitalize; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.cb-pred-conf { font-weight: 700; color: var(--text); font-variant-numeric: tabular-nums; }
.cb-bar { position: relative; height: 5px; border-radius: 5px; background: var(--bg4); }
.cb-bar-fill { position: absolute; inset: 0 auto 0 0; border-radius: 5px; background: var(--gold); transition: width 0.6s ease; }
.cb-bar-mark { position: absolute; top: -3px; bottom: -3px; width: 2px; background: var(--text3); transform: translateX(-1px); }
.cb-pred-note { font-size: 10.5px; color: var(--text3); }

.cb-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.cb-chip {
  display: inline-flex; align-items: center; gap: 5px; text-transform: capitalize;
  font-size: 12px; font-weight: 500; padding: 5px 11px; border-radius: 50px; cursor: pointer;
  background: transparent; color: var(--text3); border: 1px dashed var(--border2); transition: all 0.15s;
}
.cb-chip.is-on { background: var(--gold-bg); color: var(--text); border: 1px solid var(--gold-bd); }
/* BARU: baris tombol Tolak + Cari resep */
.cb-result-actions { display: flex; gap: 8px; }
.cb-reject-btn {
  display: flex; align-items: center; justify-content: center; gap: 6px; flex-shrink: 0;
  padding: 9px 14px; border-radius: 10px; cursor: pointer;
  background: transparent; color: var(--text2); border: 1px solid var(--border2);
  font-size: 13px; font-weight: 600; transition: all 0.15s;
}
.cb-reject-btn:hover { background: var(--danger-bg); color: var(--text); border-color: var(--text3); }
.cb-rejected-note {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  padding: 8px 12px; border-radius: 10px; font-size: 12px;
  background: var(--danger-bg); border: 1px dashed var(--border2); color: var(--text3);
}
.cb-rejected-note i { margin-right: 4px; }
.cb-undo-btn {
  background: none; border: none; padding: 0; cursor: pointer;
  color: var(--text); font-size: 12px; font-weight: 600; text-decoration: underline;
}
.cb-searched-note { background: var(--gold-bg); border-style: solid; color: var(--text2); }
.cb-result.is-rejected-card .cb-pred-list,
.cb-result.is-rejected-card .cb-chips { opacity: 0.45; }
.cb-chip:disabled { cursor: not-allowed; }

.cb-search-btn {
  flex: 1;
  display: flex; align-items: center; justify-content: center; gap: 6px;
  width: 100%; padding: 9px 14px; border-radius: 10px; border: none; cursor: pointer;
  background: var(--gold); color: var(--accent-text); font-size: 13px; font-weight: 600;
  transition: background 0.15s;
}
.cb-search-btn:hover { background: var(--gold-light); }
.cb-search-btn:disabled { opacity: 0.4; cursor: not-allowed; }

/* ── Foto terpilih ── */
.cb-selected-images {
  padding: 9px; border: 1px solid var(--gold-bd);
  border-radius: 11px; background: var(--gold-bg);
}
.cb-selected-heading {
  display: flex; align-items: center; justify-content: space-between;
  gap: 8px; margin-bottom: 8px; color: var(--text2); font-size: 11px;
}
.cb-clear-images { border: 0; background: transparent; color: var(--danger); font: inherit; cursor: pointer; text-decoration: underline; }
.cb-preview-list { display: flex; gap: 7px; overflow-x: auto; padding: 4px 0 2px; }
.cb-preview-item { position: relative; flex: 0 0 66px; }
.cb-preview-image {
  width: 66px; height: 66px; object-fit: cover; display: block;
  border-radius: 8px; border: 1px solid var(--border2);
}
.cb-preview-x {
  position: absolute; top: -4px; right: -4px;
  width: 20px; height: 20px; border-radius: 50%; border: none; cursor: pointer;
  background: var(--text); color: var(--bg); font-size: 13px;
  display: flex; align-items: center; justify-content: center;
}
.cb-notice { font-size: 11px; color: var(--text3); margin-top: 6px; }

.typing { display: inline-flex; gap: 4px; align-items: center; height: 20px; }
.typing span {
  width: 6px; height: 6px; background: var(--gold); border-radius: 50%;
  animation: bounce-dot 1.2s infinite;
}
.typing span:nth-child(2) { animation-delay: 0.2s; }
.typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes bounce-dot {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

.cb-foot {
  padding: 12px 14px; background: var(--bg2);
  border-top: 1px solid var(--border); display: flex; flex-direction: column; gap: 9px;
}
.cb-input-row { display: flex; gap: 8px; }
.cb-input {
  flex: 1; min-width: 0; background: var(--bg3); border: 1px solid var(--border);
  border-radius: 50px; padding: 9px 16px; font-size: 13px; color: var(--text);
  outline: none; transition: border-color 0.15s; font-family: 'Outfit', sans-serif;
}
.cb-input:focus { border-color: var(--gold); }
.cb-input::placeholder { color: var(--text4); }
.cb-send {
  width: 38px; height: 38px; border-radius: 50%; background: var(--gold); border: none;
  color: var(--accent-text); font-size: 14px; cursor: pointer; flex-shrink: 0;
  display: flex; align-items: center; justify-content: center; transition: background 0.15s;
}
.cb-send:hover { background: var(--gold-light); }
.cb-send:disabled { opacity: 0.4; cursor: not-allowed; }
.cb-imgrow {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  font-size: 12px; color: var(--text3); background: var(--bg3);
  border: 1.5px dashed var(--border2); border-radius: 10px; padding: 8px 12px; transition: all 0.15s;
}
.cb-imgpick { display: flex; align-items: center; gap: 14px; }
.cb-imglabel { display: flex; align-items: center; gap: 6px; cursor: pointer; min-width: 0; }
.cb-imglabel:hover { color: var(--text2); }
.cb-imglabel i { font-size: 15px; color: var(--gold); }
.cb-imgbtn {
  margin-left: auto; background: var(--gold); border: none;
  color: var(--accent-text); font-size: 12px; font-weight: 600;
  padding: 5px 12px; border-radius: 7px; cursor: pointer; display: flex; align-items: center; gap: 4px;
}
.cb-imgbtn:disabled { opacity: 0.45; cursor: not-allowed; }
.cb-pop-enter-active, .cb-pop-leave-active { transition: all 0.26s cubic-bezier(0.4,0,0.2,1); }
.cb-pop-enter-from, .cb-pop-leave-to { opacity: 0; transform: translateY(14px) scale(0.97); }

/* ════════════════════════════════
   FOOTER
════════════════════════════════ */
.site-footer {
  background: var(--footer-bg); border-top: 1px solid var(--border);
  padding: 32px; margin-top: auto;
}
.footer-inner {
  display: flex; flex-wrap: wrap; align-items: center;
  justify-content: space-between; gap: 20px; max-width: 100%;
}
.footer-brand { display: flex; align-items: center; gap: 13px; }
.footer-name { font-family: 'Playfair Display', serif; font-size: 20px; color: var(--text); font-weight: 700; }
.footer-name em { color: var(--gold); font-style: italic; }
.footer-time { font-size: 11px; color: var(--text4); margin-top: 2px; }
.footer-copy { font-size: 11px; color: var(--text4); }
.footer-links { display: flex; gap: 6px; flex-wrap: wrap; }
.footer-link {
  font-size: 13px; font-weight: 500; color: var(--text3); background: transparent; cursor: pointer;
  padding: 6px 14px; border-radius: 50px; border: 1px solid var(--border);
  transition: all 0.18s;
}
.footer-link:hover { color: var(--gold); border-color: var(--gold-bd); background: var(--gold-bg); }
.footer-socials { display: flex; gap: 10px; }
.soc-btn {
  width: 38px; height: 38px; border-radius: 50%;
  border: 1px solid var(--border); color: var(--text3); font-size: 15px;
  display: flex; align-items: center; justify-content: center; transition: all 0.18s;
}
.soc-btn:hover { background: var(--gold-bg); color: var(--gold); border-color: var(--gold-bd); }

@media (max-width: 900px) {
  .nav-right, .nav-search { display: none !important; }
  .hamburger { display: block; }
  .nav-inner { padding: 0 20px; }
}
@media (min-width: 901px) { .mobile-menu { display: none !important; } }
@media (max-width: 600px) {
  .footer-inner { flex-direction: column; text-align: center; }
  .footer-links, .footer-socials { justify-content: center; }
  .cb-wrap { right: 16px; bottom: 16px; }
  .cb-messages { height: 52vh; }
}
</style>  