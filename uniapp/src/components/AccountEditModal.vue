<!--
  账号设置弹窗
  - mode="username"：修改用户名
  - mode="password"：修改密码；账号还没有密码时改为「设置密码」，不需要旧密码
  - 保存成功后通过 saved 事件把最新结果交给父组件
-->

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http'

const props = defineProps({
  mode: { type: String, required: true }, // 'username' | 'password'
  token: { type: String, required: true },
  currentUsername: { type: String, default: '' },
  hasPassword: { type: Boolean, default: false },
})

const emit = defineEmits(['close', 'saved'])

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

const isUsername = computed(() => props.mode === 'username')
const isPasswordChange = computed(() => !isUsername.value && props.hasPassword)

const title = computed(() => {
  if (isUsername.value) return '修改用户名'
  return props.hasPassword ? '修改密码' : '设置密码'
})

const subtitle = computed(() => {
  if (isUsername.value) {
    return '用户名会显示在侧栏和历史记录中，支持 3–20 个字符。'
  }
  if (props.hasPassword) {
    return '定期更换密码可以让账号更安全，修改后请使用新密码登录。'
  }
  return '当前账号还没有密码，设置后即可使用「手机号 / 用户名 + 密码」登录。'
})

const submitLabel = computed(() => (isPending.value ? '保存中…' : '保存修改'))

const newUsername = ref(props.currentUsername || '')
const oldPassword = ref('')
const newPassword = ref('')
const confirmPassword = ref('')
const errorMessage = ref('')
const isPending = ref(false)

const formRef = ref(null)
let previousBodyOverflow = ''

function requestClose() {
  if (isPending.value) return
  emit('close')
}

async function send(url, payload, prefix) {
  isPending.value = true
  try {
    const res = await fetchApi(url, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${props.token}`,
      },
      body: JSON.stringify(payload),
    })
    if (!res.ok) {
      throw new Error(await readError(res, prefix))
    }
    return true
  } catch (error) {
    errorMessage.value = toErrorMessage(error, prefix)
    return false
  } finally {
    isPending.value = false
  }
}

async function handleSubmit() {
  if (isPending.value) return
  errorMessage.value = ''

  if (isUsername.value) {
    const username = newUsername.value.trim()
    if (username.length < 3 || username.length > 20) {
      errorMessage.value = '用户名长度应为 3–20 个字符'
      return
    }
    if (username === (props.currentUsername || '').trim()) {
      errorMessage.value = '新用户名与当前用户名相同'
      return
    }

    const ok = await send(
      `${baseUrl}/auth/username`,
      { new_username: username },
      '修改用户名失败',
    )
    if (ok) emit('saved', { type: 'username', username })
    return
  }

  if (props.hasPassword && !oldPassword.value) {
    errorMessage.value = '请输入当前密码'
    return
  }
  if (props.hasPassword && (oldPassword.value.length < 8 || oldPassword.value.length > 32)) {
    errorMessage.value = '当前密码长度应为 8–32 位'
    return
  }
  if (newPassword.value.length < 8 || newPassword.value.length > 32) {
    errorMessage.value = '密码长度应为 8–32 位'
    return
  }
  if (newPassword.value !== confirmPassword.value) {
    errorMessage.value = '两次输入的密码不一致'
    return
  }

  const payload = { new_password: newPassword.value }
  if (props.hasPassword) payload.old_password = oldPassword.value

  const ok = await send(`${baseUrl}/auth/password`, payload, '保存密码失败')
  if (ok) emit('saved', { type: 'password' })
}

function onKeydown(event) {
  if (event.key === 'Escape') requestClose()
}

onMounted(async () => {
  previousBodyOverflow = document.body.style.overflow
  document.body.style.overflow = 'hidden'
  document.addEventListener('keydown', onKeydown)

  await nextTick()
  formRef.value?.querySelector('input')?.focus()
})

onBeforeUnmount(() => {
  document.body.style.overflow = previousBodyOverflow
  document.removeEventListener('keydown', onKeydown)
})
</script>

<template>
  <Teleport to="body">
    <div class="account-overlay" @click.self="requestClose">
      <section class="account-card" role="dialog" aria-modal="true" aria-labelledby="account-modal-title">
        <header class="account-head">
          <span class="account-icon" aria-hidden="true">
            <svg v-if="isUsername" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
              stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="8" r="3.6" />
              <path d="M5 20a7 7 0 0 1 14 0" />
            </svg>
            <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
              stroke-linecap="round" stroke-linejoin="round">
              <rect x="5" y="10.5" width="14" height="9.5" rx="2.2" />
              <path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7M12 14v2.5" />
            </svg>
          </span>
          <div class="account-heading">
            <h2 id="account-modal-title" class="account-title">{{ title }}</h2>
            <p class="account-subtitle">{{ subtitle }}</p>
          </div>
          <button class="account-close" type="button" aria-label="关闭" :disabled="isPending" @click="requestClose">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round">
              <line x1="6" y1="6" x2="18" y2="18" />
              <line x1="18" y1="6" x2="6" y2="18" />
            </svg>
          </button>
        </header>

        <form ref="formRef" class="account-form" @submit.prevent="handleSubmit">
          <ErrorNotice v-if="errorMessage" title="" :message="errorMessage" @dismiss="errorMessage = ''" />

          <template v-if="isUsername">
            <div class="account-field">
              <label for="account-username">新用户名</label>
              <input id="account-username" v-model="newUsername" class="account-input" type="text" name="username"
                maxlength="20" autocomplete="username" placeholder="输入 3–20 个字符" />
              <p class="account-hint">支持中英文、数字，保存后立即生效。</p>
            </div>
          </template>

          <template v-else>
            <div v-if="isPasswordChange" class="account-field">
              <label for="account-old-password">当前密码</label>
              <input id="account-old-password" v-model="oldPassword" class="account-input" type="password"
                name="oldPassword" maxlength="32" autocomplete="current-password" placeholder="请输入当前密码" />
            </div>

            <div class="account-field">
              <label for="account-new-password">{{ isPasswordChange ? '新密码' : '密码' }}</label>
              <input id="account-new-password" v-model="newPassword" class="account-input" type="password"
                name="newPassword" minlength="8" maxlength="32" autocomplete="new-password"
                placeholder="请设置 8–32 位密码" />
              <p class="account-hint">建议同时包含字母和数字，长度 8–32 位。</p>
            </div>

            <div class="account-field">
              <label for="account-confirm-password">确认密码</label>
              <input id="account-confirm-password" v-model="confirmPassword" class="account-input" type="password"
                name="confirmPassword" minlength="8" maxlength="32" autocomplete="new-password"
                placeholder="请再次输入密码" />
            </div>
          </template>

          <footer class="account-actions">
            <button class="account-btn" type="button" :disabled="isPending" @click="requestClose">取消</button>
            <button class="account-btn account-btn--primary" type="submit" :disabled="isPending">
              {{ submitLabel }}
            </button>
          </footer>
        </form>
      </section>
    </div>
  </Teleport>
</template>

<style scoped>
.account-overlay {
  position: fixed;
  inset: 0;
  z-index: 130;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(18, 32, 31, 0.45);
  backdrop-filter: blur(3px);
  animation: account-fade 0.2s ease both;
}

.account-card {
  width: min(100%, 430px);
  max-height: calc(100dvh - 40px);
  overflow-y: auto;
  padding: 24px;
  border: 1px solid #e5e7e3;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 24px 60px -28px rgba(18, 32, 31, 0.45);
  color: #1f2421;
  font-family: "Inter", "HarmonyOS Sans SC", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", system-ui,
    -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
  animation: account-rise 0.24s cubic-bezier(0.22, 0.8, 0.3, 1) both;
}

.account-head {
  display: flex;
  gap: 13px;
  align-items: flex-start;
}

.account-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: #eef6f1;
  color: #2f6b57;
}

.account-icon svg {
  width: 22px;
  height: 22px;
}

.account-heading {
  flex: 1;
  min-width: 0;
}

.account-title {
  margin: 1px 0 0;
  color: #1f2421;
  font-size: 20px;
  font-weight: 700;
  letter-spacing: -0.02em;
  line-height: 1.3;
}

.account-subtitle {
  margin: 6px 0 0;
  color: #6a706b;
  font-size: 12.5px;
  line-height: 1.6;
}

.account-close {
  display: grid;
  place-items: center;
  flex: none;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 0;
  border-radius: 8px;
  background: transparent;
  color: #8d938e;
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease;
}

.account-close svg {
  width: 16px;
  height: 16px;
}

.account-close:hover:not(:disabled) {
  background: #f2f4f1;
  color: #3a403c;
}

.account-close:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.account-form {
  display: flex;
  flex-direction: column;
  gap: 15px;
  margin-top: 20px;
}

.account-form :deep(.error-notice) {
  margin-bottom: 0;
}

.account-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
}

.account-field > label {
  color: #33433f;
  font-size: 12.5px;
  font-weight: 600;
}

.account-input {
  width: 100%;
  height: 44px;
  padding: 0 13px;
  border: 1px solid #e5e7e3;
  border-radius: 10px;
  outline: none;
  background: #fbfcfa;
  color: #1f2421;
  font: inherit;
  font-size: 14px;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
}

.account-input::placeholder {
  color: #a9b5b2;
}

.account-input:focus {
  border-color: #2f6b57;
  background: #fff;
  box-shadow: 0 0 0 3px rgba(47, 107, 87, 0.14);
}

.account-hint {
  margin: 0;
  color: #8d938e;
  font-size: 11.5px;
  line-height: 1.5;
}

.account-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 5px;
}

.account-btn {
  height: 40px;
  padding: 0 18px;
  border: 1px solid #dfe3de;
  border-radius: 10px;
  background: #fff;
  color: #3a403c;
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease, opacity 0.16s ease;
}

.account-btn:hover:not(:disabled) {
  border-color: #2f6b57;
  background: #f5f9f7;
  color: #245444;
}

.account-btn--primary {
  min-width: 104px;
  border-color: #2f6b57;
  background: #2f6b57;
  color: #fff;
}

.account-btn--primary:hover:not(:disabled) {
  border-color: #245444;
  background: #245444;
  color: #fff;
}

.account-btn:focus-visible {
  outline: 3px solid rgba(47, 107, 87, 0.28);
  outline-offset: 2px;
}

.account-btn:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

@keyframes account-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes account-rise {
  from {
    opacity: 0;
    transform: translateY(12px);
  }

  to {
    opacity: 1;
    transform: none;
  }
}

@media (max-width: 480px) {
  .account-overlay {
    padding: 14px;
  }

  .account-card {
    padding: 20px 18px;
    border-radius: 16px;
  }

  .account-title {
    font-size: 18px;
  }

  .account-actions {
    flex-direction: column-reverse;
  }

  .account-btn {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {

  .account-overlay,
  .account-card {
    animation: none;
  }
}
</style>
