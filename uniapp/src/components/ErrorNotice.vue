<script setup>
import AppIcon from './AppIcon.vue'
defineProps({
  message: { type: String, default: '' },
  title: { type: String, default: '出错了' },
  dismissible: { type: Boolean, default: true },
})

defineEmits(['dismiss'])
</script>

<template>
  <div v-if="message" class="error-notice" role="alert" aria-live="assertive">
    <span class="error-notice-icon" aria-hidden="true">
      <AppIcon name="icon-07af5a12d7" />
    </span>

    <div class="error-notice-body">
      <p v-if="title" class="error-notice-title">{{ title }}</p>
      <p class="error-notice-text">{{ message }}</p>
    </div>

    <button v-if="dismissible" class="error-notice-close" type="button" aria-label="关闭错误提示" @click="$emit('dismiss')">
      <AppIcon name="icon-9efaf664f7" />
    </button>
  </div>
</template>

<style scoped>
.error-notice {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 12px;
  border: 1px solid #ecd7d2;
  border-radius: 10px;
  background: #fdf5f3;
  color: #8c342c;
  animation: error-in 0.22s ease both;
}

.error-notice-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 22px;
  height: 22px;
  margin-top: 1px;
  border-radius: 50%;
  background: rgba(180, 69, 59, 0.09);
  color: var(--danger, #b4453b);
}

.error-notice-icon svg ,

.error-notice-icon .app-icon {
  width: 15px;
  height: 15px;
}

.error-notice-body {
  flex: 1;
  min-width: 0;
}

.error-notice-title {
  margin: 0 0 2px;
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.01em;
}

.error-notice-text {
  margin: 0;
  font-size: 13px;
  line-height: 1.55;
  word-break: break-word;
}

.error-notice-close {
  display: grid;
  place-items: center;
  flex: none;
  width: 24px;
  height: 24px;
  padding: 0;
  border: 0;
  border-radius: 7px;
  background: transparent;
  color: #b46860;
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease;
}

.error-notice-close:hover {
  background: rgba(180, 69, 59, 0.09);
  color: #7f2f28;
}

.error-notice-close:focus-visible {
  outline: 2px solid rgba(180, 69, 59, 0.4);
  outline-offset: 1px;
}

.error-notice-close svg ,

.error-notice-close .app-icon {
  width: 14px;
  height: 14px;
}

@keyframes error-in {
  from {
    opacity: 0;
    transform: translateY(-4px);
  }

  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .error-notice {
    animation: none;
  }
}
</style>
