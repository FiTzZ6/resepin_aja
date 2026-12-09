<!-- ════════════════════════════════════
  ScrollWords.vue
  Judul yang muncul per kata saat discroll (GSAP + ScrollTrigger).

  Contoh:
    <ScrollWords tag="h1" class="section-title" text="Temukan *Resep*" />
    <ScrollWords tag="h4" class="card-title" text="Foto Resep">
      <i class="bi bi-image"></i>      ← slot = ikon di depan judul
    </ScrollWords>

  Kata di antara *bintang* dirender sebagai <em> (aksen).
════════════════════════════════════ -->
<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { gsap } from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'

gsap.registerPlugin(ScrollTrigger)

const props = defineProps({
  text: { type: [String, Number], default: '' },
  tag: { type: String, default: 'h2' },
  start: { type: String, default: 'top 88%' },   // kapan animasi mulai
  stagger: { type: Number, default: 0.07 },      // jeda antar kata
  duration: { type: Number, default: 0.8 },
  scrub: { type: [Boolean, Number], default: false }, // true = mengikuti posisi scroll
  replay: { default: null },                     // ubah nilainya untuk memutar ulang
})

const root = ref(null)
let ctx = null

const words = computed(() => {
  let accent = false
  return String(props.text ?? '')
    .trim()
    .split(/\s+/)
    .filter(Boolean)
    .map((raw) => {
      let w = raw
      if (w.startsWith('*')) { accent = true; w = w.slice(1) }
      const isAccent = accent
      if (w.endsWith('*')) { accent = false; w = w.slice(0, -1) }
      return { text: w, accent: isAccent }
    })
    .filter((w) => w.text)
})

const plainText = computed(() => words.value.map((w) => w.text).join(' '))

const build = () => {
  ctx?.revert()
  ctx = null
  const el = root.value
  if (!el) return
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return

  ctx = gsap.context(() => {
    const inners = el.querySelectorAll('.sw-inner')
    if (!inners.length) return

    gsap.fromTo(
      inners,
      { yPercent: 115, opacity: 0, rotate: 6 },
      {
        yPercent: 0,
        opacity: 1,
        rotate: 0,
        transformOrigin: '0% 100%',
        duration: props.duration,
        ease: 'power3.out',
        stagger: props.stagger,
        scrollTrigger: {
          trigger: el,
          start: props.start,
          end: 'bottom 55%',
          scrub: props.scrub,
          toggleActions: 'play none none reverse',
        },
      }
    )
  }, el)
}

onMounted(build)
watch(() => [props.text, props.replay], () => nextTick(build))
onBeforeUnmount(() => ctx?.revert())
</script>

<template>
  <component :is="tag" ref="root" class="sw" :aria-label="plainText">
    <slot />
    <span class="sw-text" aria-hidden="true">
      <template v-for="(w, i) in words" :key="`${i}-${w.text}`">
        <span class="sw-word"><component :is="w.accent ? 'em' : 'span'" class="sw-inner">{{ w.text }}</component></span>{{ i < words.length - 1 ? ' ' : '' }}
      </template>
    </span>
  </component>
</template>

<style scoped>
.sw-word {
  display: inline-block;
  overflow: hidden;
  vertical-align: top;
  /* ruang ekstra agar huruf miring & descender tidak terpotong */
  padding: 0 0.06em 0.14em;
  margin: 0 -0.06em -0.14em;
}
.sw-inner {
  display: inline-block;
  will-change: transform, opacity;
}
</style>
