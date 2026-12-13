<script setup>
import { computed } from 'vue'
import icons from '../utils/icons'

const props = defineProps({
  name: { type: String, required: true },
})

const maskStyle = computed(() => {
  const svg = icons[props.name]
  if (!svg) return ''
  const url = `url("data:image/svg+xml,${encodeURIComponent(svg)}")`
  return `-webkit-mask-image:${url};mask-image:${url};`
})
</script>

<template>
  <view class="app-icon" :style="maskStyle" />
</template>
