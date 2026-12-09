// ════════════════════════════════════
//  Lenis smooth scroll + sinkronisasi GSAP ScrollTrigger
// ════════════════════════════════════
import Lenis from 'lenis'
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

let lenis = null
let tick = null

const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

export function initLenis() {
  if (lenis || typeof window === 'undefined') return lenis
  if (prefersReducedMotion()) return null

  lenis = new Lenis({
    duration: 1.15,
    easing: (t) => Math.min(1, 1.001 - Math.pow(2, -10 * t)),
    smoothWheel: true,
    autoRaf: false, // RAF dipegang oleh ticker GSAP
  })

  // Setiap Lenis scroll → ScrollTrigger ikut update
  lenis.on('scroll', ScrollTrigger.update)

  tick = (time) => lenis?.raf(time * 1000)
  gsap.ticker.add(tick)
  gsap.ticker.lagSmoothing(0)

  return lenis
}

export function destroyLenis() {
  if (tick) gsap.ticker.remove(tick)
  gsap.ticker.lagSmoothing(500, 33)
  lenis?.destroy()
  lenis = null
  tick = null
}

export const getLenis = () => lenis

// Scroll halus ke elemen; fallback ke native jika Lenis tidak aktif
export function scrollToTarget(target, { offset = -90, ...rest } = {}) {
  if (lenis) {
    lenis.scrollTo(target, { offset, duration: 1, ...rest })
    return
  }
  const el = typeof target === 'string' ? document.querySelector(target) : target
  if (!el) return
  const top = el.getBoundingClientRect().top + window.scrollY + offset
  window.scrollTo({ top, behavior: 'smooth' })
}
