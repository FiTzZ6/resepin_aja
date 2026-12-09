// ════════════════════════════════════
//  Preset animasi Motion (motion-v) untuk card
// ════════════════════════════════════
export const ease = [0.22, 1, 0.36, 1]

const spring = { type: 'spring', stiffness: 320, damping: 24 }

// Animasi masuk saat card terlihat di viewport.
// Pakai: <motion.div v-bind="cardIn(0.1)" />
export const cardIn = (delay = 0, distance = 36) => ({
  initial: { opacity: 0, y: distance, scale: 0.97 },
  whileInView: {
    opacity: 1, y: 0, scale: 1,
    transition: { duration: 0.65, ease, delay },
  },
  inViewOptions: { once: true, amount: 0.15 },
  transition: spring, // dipakai saat hover selesai (kembali ke posisi)
})

// Hover untuk card kecil/sedang (resep, ulasan, statistik)
export const cardHover = { y: -8, scale: 1.015, transition: spring }

// Hover halus untuk card besar (form, deskripsi, widget)
export const cardHoverSoft = { y: -3, transition: spring }

export const cardPress = { scale: 0.98 }

export const staggerDelay = (i, step = 0.06, max = 6) => Math.min(i, max) * step
