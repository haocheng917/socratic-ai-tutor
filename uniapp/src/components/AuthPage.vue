<!--
  登录 / 注册页
  - 手机号 + 验证码：未注册的手机号会自动注册
  - 手机号 / 用户名 + 密码：已有密码的账号可直接登录
  - 登录成功后把 need_password_setup 交给上层，由上层提示用户设置密码
  - 用户名允许为空，不提示补全
-->

<script setup>
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http'

const emit = defineEmits(['login-success'])
const props = defineProps({
  // 父组件传来的提示，例如 token 失效后被动返回登录页
  notice: { type: String, default: '' },
})
const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

const PHONE_PATTERN = /^1[3-9]\d{9}$/
const CODE_COOLDOWN = 60

const mode = ref('phone')
const errorMessage = ref(props.notice)
const successMessage = ref('')
const isSubmitting = ref(false)

const phoneNumber = ref('')
const verifyCode = ref('')
const identifier = ref('')
const password = ref('')
// 忘记密码：验证手机号后直接设置新密码
const newPassword = ref('')
const confirmPassword = ref('')

const panelTitle = computed(() => ({
  phone: '手机号登录 / 注册',
  password: '密码登录',
  reset: '重置密码',
}[mode.value]))

const panelSubtitle = computed(() => ({
  phone: '未注册的手机号验证后将自动创建账号。',
  password: '使用手机号或用户名 + 密码登录。',
  reset: '验证手机号后设置新密码，之后请用新密码登录。',
}[mode.value]))

const isSendingCode = ref(false)
const countdown = ref(0)
let countdownTimer = null

const canSendCode = computed(
  () => countdown.value === 0 && !isSendingCode.value,
)

const sendCodeLabel = computed(() => {
  if (countdown.value > 0) return `${countdown.value}s 后重发`
  return isSendingCode.value ? '发送中…' : '获取验证码'
})

const submitLabel = computed(() => {
  if (isSubmitting.value) return mode.value === 'reset' ? '重置中…' : '登录中…'
  if (mode.value === 'reset') return '重置密码'
  return mode.value === 'phone' ? '登录 / 注册' : '登录'
})

watch(
  () => props.notice,
  (value) => {
    if (value) errorMessage.value = value
  },
)

function stopCountdown() {
  if (countdownTimer) {
    clearInterval(countdownTimer)
    countdownTimer = null
  }
}

function startCountdown() {
  stopCountdown()
  countdown.value = CODE_COOLDOWN
  countdownTimer = setInterval(() => {
    countdown.value -= 1
    if (countdown.value <= 0) {
      countdown.value = 0
      stopCountdown()
    }
  }, 1000)
}

onBeforeUnmount(stopCountdown)

function switchMode(nextMode) {
  if (mode.value === nextMode) return
  mode.value = nextMode
  errorMessage.value = ''
  successMessage.value = ''
}

// 进入重置密码：如果之前输入的是手机号，顺手带过去
function startReset() {
  const typed = identifier.value.trim()
  if (PHONE_PATTERN.test(typed)) phoneNumber.value = typed
  verifyCode.value = ''
  newPassword.value = ''
  confirmPassword.value = ''
  switchMode('reset')
}

async function sendCode() {
  const phone = phoneNumber.value.trim()
  if (!PHONE_PATTERN.test(phone)) {
    errorMessage.value = '请输入正确的 11 位手机号'
    return
  }
  if (!canSendCode.value) return

  errorMessage.value = ''
  isSendingCode.value = true
  try {
    const res = await fetchApi(`${baseUrl}/auth/send-code`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        phone_number: phone,
        // 重置密码使用单独的短信模板；登录沿用原模板
        ...(mode.value === 'reset' ? { purpose: 'password_reset' } : {}),
      }),
    })
    if (!res.ok) {
      throw new Error(await readError(res, '发送验证码失败'))
    }
    startCountdown()
  } catch (error) {
    errorMessage.value = toErrorMessage(error, '发送验证码失败')
  } finally {
    isSendingCode.value = false
  }
}

async function handleReset() {
  const phone = phoneNumber.value.trim()
  if (!PHONE_PATTERN.test(phone)) {
    errorMessage.value = '请输入正确的 11 位手机号'
    return
  }
  if (!verifyCode.value.trim()) {
    errorMessage.value = '请输入短信验证码'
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

  errorMessage.value = ''
  isSubmitting.value = true
  try {
    const res = await fetchApi(`${baseUrl}/auth/reset-password`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        phone_number: phone,
        varify_code: verifyCode.value.trim(),
        new_password: newPassword.value,
      }),
    })
    if (!res.ok) {
      throw new Error(await readError(res, '重置密码失败'))
    }
    // 重置成功后回到密码登录，并把手机号带到账号输入框
    identifier.value = phone
    password.value = ''
    verifyCode.value = ''
    newPassword.value = ''
    confirmPassword.value = ''
    successMessage.value = '密码已重置，请使用新密码登录'
    mode.value = 'password'
  } catch (error) {
    errorMessage.value = toErrorMessage(error, '重置密码失败')
  } finally {
    isSubmitting.value = false
  }
}

async function handleSubmit() {
  if (isSubmitting.value) return
  if (mode.value === 'reset') {
    await handleReset()
    return
  }

  let endpoint = ''
  let payload = null
  const prefix = mode.value === 'phone' ? '登录/注册失败' : '登录失败'

  if (mode.value === 'phone') {
    const phone = phoneNumber.value.trim()
    if (!PHONE_PATTERN.test(phone)) {
      errorMessage.value = '请输入正确的 11 位手机号'
      return
    }
    if (!verifyCode.value.trim()) {
      errorMessage.value = '请输入短信验证码'
      return
    }
    endpoint = `${baseUrl}/auth/phone-login`
    payload = { phone_number: phone, varify_code: verifyCode.value.trim() }
  } else {
    if (!identifier.value.trim()) {
      errorMessage.value = '请输入手机号或用户名'
      return
    }
    if (!password.value) {
      errorMessage.value = '请输入密码'
      return
    }
    if (password.value.length < 8 || password.value.length > 32) {
      errorMessage.value = '密码长度应为 8–32 位'
      return
    }
    endpoint = `${baseUrl}/auth/password-login`
    payload = { identifier: identifier.value.trim(), password: password.value }
  }

  errorMessage.value = ''
  isSubmitting.value = true
  try {
    const res = await fetchApi(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    })
    if (!res.ok) {
      throw new Error(await readError(res, prefix))
    }
    const data = await res.json()
    // 密码登录接口返回的是纯 token 字符串，手机号登录返回带标记的对象
    const token = typeof data === 'string' ? data : data?.access_token
    if (!token) {
      throw new Error('登录失败：服务端未返回令牌')
    }
    emit('login-success', {
      token,
      needPasswordSetup: typeof data === 'object' && data !== null
        ? Boolean(data.need_password_setup)
        : false,
    })
  } catch (error) {
    errorMessage.value = toErrorMessage(error, prefix)
  } finally {
    isSubmitting.value = false
  }
}
</script>

<template>
  <div class="auth-page">
    <main class="auth-card">
      <section class="auth-brand" aria-label="启问介绍">
        <a class="auth-logo" href="/">
          <span class="auth-logo-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
              stroke-linejoin="round">
              <path
                d="M21 11.5a8.4 8.4 0 0 1-8.5 8.3 9.8 9.8 0 0 1-3.2-.6L4 21l1.7-4.5A8 8 0 0 1 4 11.5 8.4 8.4 0 0 1 12.5 3 8.4 8.4 0 0 1 21 11.5Z" />
              <path d="M9 10.5h6M9 13.5h3.5" />
            </svg>
          </span>
          <span>启问</span>
        </a>

        <div class="auth-brand-copy">
          <h1 class="auth-tagline">好问题，<br /><em>比答案更重要。</em></h1>
          <p class="auth-desc">不直接给答案，用一个个问题带你拆解难题，让理解真正发生。</p>
        </div>
      </section>

      <section class="auth-panel" aria-label="账号登录与注册">
        <div v-if="mode !== 'reset'" class="auth-tabs" role="tablist" aria-label="登录方式">
          <button class="auth-tab" :class="{ 'is-active': mode === 'phone' }" type="button" role="tab"
            :aria-selected="mode === 'phone'" @click="switchMode('phone')">
            手机号登录 / 注册
          </button>
          <button class="auth-tab" :class="{ 'is-active': mode === 'password' }" type="button" role="tab"
            :aria-selected="mode === 'password'" @click="switchMode('password')">
            密码登录
          </button>
        </div>

        <header class="auth-head">
          <h2 class="auth-title">{{ panelTitle }}</h2>
          <p class="auth-subtitle">{{ panelSubtitle }}</p>
        </header>

        <!-- 手机号 + 验证码 -->
        <form v-if="mode === 'phone'" class="auth-form" @submit.prevent="handleSubmit">
          <ErrorNotice v-if="errorMessage" title="" :message="errorMessage" @dismiss="errorMessage = ''" />

          <div class="auth-field">
            <label for="login-phone">手机号</label>
            <input v-model="phoneNumber" class="auth-input" id="login-phone" name="phone" type="tel" inputmode="numeric"
              maxlength="11" placeholder="请输入 11 位手机号" autocomplete="tel" required />
          </div>

          <div class="auth-field">
            <label for="login-code">验证码</label>
            <div class="auth-code-row">
              <input v-model="verifyCode" class="auth-input" id="login-code" name="verifyCode" type="text"
                inputmode="numeric" maxlength="6" placeholder="6 位短信验证码" autocomplete="one-time-code" required />
              <button class="auth-send-code" type="button" :disabled="!canSendCode" @click="sendCode">
                {{ sendCodeLabel }}
              </button>
            </div>
            <p class="auth-hint">验证码 5 分钟内有效；未注册的手机号将自动注册。</p>
          </div>

          <button class="auth-submit" type="submit" :disabled="isSubmitting">
            {{ submitLabel }}
          </button>

          <p class="auth-switch">
            已有密码？<button class="auth-link" type="button" @click="switchMode('password')">使用密码登录</button>
          </p>
        </form>

        <!-- 忘记密码：手机号验证码 + 新密码 -->
        <form v-else-if="mode === 'reset'" class="auth-form" @submit.prevent="handleSubmit">
          <ErrorNotice v-if="errorMessage" title="" :message="errorMessage" @dismiss="errorMessage = ''" />

          <div class="auth-field">
            <label for="reset-phone">手机号</label>
            <input v-model="phoneNumber" class="auth-input" id="reset-phone" name="phone" type="tel" inputmode="numeric"
              maxlength="11" placeholder="请输入注册手机号" autocomplete="tel" required />
          </div>

          <div class="auth-field">
            <label for="reset-code">验证码</label>
            <div class="auth-code-row">
              <input v-model="verifyCode" class="auth-input" id="reset-code" name="verifyCode" type="text"
                inputmode="numeric" maxlength="6" placeholder="6 位短信验证码" autocomplete="one-time-code" required />
              <button class="auth-send-code" type="button" :disabled="!canSendCode" @click="sendCode">
                {{ sendCodeLabel }}
              </button>
            </div>
            <p class="auth-hint">验证码 5 分钟内有效。</p>
          </div>

          <div class="auth-field">
            <label for="reset-password">新密码</label>
            <input v-model="newPassword" class="auth-input" id="reset-password" name="newPassword" type="password"
              placeholder="请设置 8–32 位新密码" autocomplete="new-password" minlength="8" maxlength="32" required />
          </div>

          <div class="auth-field">
            <label for="reset-confirm">确认新密码</label>
            <input v-model="confirmPassword" class="auth-input" id="reset-confirm" name="confirmPassword"
              type="password" placeholder="请再次输入新密码" autocomplete="new-password" minlength="8" maxlength="32"
              required />
          </div>

          <button class="auth-submit" type="submit" :disabled="isSubmitting">
            {{ submitLabel }}
          </button>

          <p class="auth-switch">
            想起密码了？<button class="auth-link" type="button" @click="switchMode('password')">返回密码登录</button>
          </p>
        </form>

        <!-- 手机号 / 用户名 + 密码 -->
        <form v-else class="auth-form" @submit.prevent="handleSubmit">
          <p v-if="successMessage" class="auth-success" role="status">{{ successMessage }}</p>
          <ErrorNotice v-if="errorMessage" title="" :message="errorMessage" @dismiss="errorMessage = ''" />

          <div class="auth-field">
            <label for="login-identifier">手机号 / 用户名</label>
            <input v-model="identifier" class="auth-input" id="login-identifier" name="identifier" type="text"
              placeholder="请输入手机号或用户名" autocomplete="username" required />
          </div>

          <div class="auth-field">
            <div class="auth-label-row">
              <label for="login-password">密码</label>
              <button class="auth-link auth-forgot" type="button" @click="startReset">忘记密码？</button>
            </div>
            <input v-model="password" class="auth-input" id="login-password" name="password" type="password"
              placeholder="请输入密码" autocomplete="current-password" minlength="8" maxlength="32" required />
            <p class="auth-hint">密码 8–32 位。首次使用手机号登录的用户请先用验证码登录并设置密码。</p>
          </div>

          <button class="auth-submit" type="submit" :disabled="isSubmitting">
            {{ submitLabel }}
          </button>

          <p class="auth-switch">
            没有密码？<button class="auth-link" type="button" @click="switchMode('phone')">使用手机号登录 / 注册</button>
          </p>
        </form>
      </section>
    </main>
  </div>
</template>

<style scoped>
.auth-page {
  --auth-ink: #1f2421;
  --auth-muted: #6a706b;
  --auth-line: #e5e7e3;
  --auth-accent: #2f6b57;
  --auth-accent-strong: #245444;

  height: 100dvh;
  min-height: 100dvh;
  width: 100%;
  padding: 32px;
  overflow-y: auto;
  display: flex;
  color: var(--auth-ink);
  color-scheme: light;
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", system-ui, -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
  background: #ffffff;
}

.auth-card {
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1.02fr) minmax(0, 0.98fr);
  width: min(100%, 980px);
  margin: auto;
  overflow: hidden;
  border: 1px solid var(--auth-line);
  border-radius: 20px;
  background: #fff;
  box-shadow: 0 20px 50px -40px rgba(31, 36, 33, 0.4);
  animation: auth-rise 0.5s cubic-bezier(0.22, 0.8, 0.3, 1) both;
}

/* ---------- 左侧品牌区 ---------- */

.auth-brand {
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 42px 44px 32px;
  overflow: hidden;
  color: #fff;
  background: #233029;
}

.auth-logo {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 10px;
  align-self: flex-start;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.02em;
  text-decoration: none;
}

.auth-logo-mark {
  display: grid;
  place-items: center;
  width: 36px;
  height: 36px;
  border: 1px solid rgba(255, 255, 255, 0.18);
  border-radius: 11px;
  background: rgba(255, 255, 255, 0.11);
}

.auth-logo-mark svg {
  width: 21px;
  height: 21px;
}

.auth-brand-copy {
  position: relative;
  z-index: 1;
  margin-top: clamp(48px, 8vh, 84px);
}

.auth-tagline {
  margin: 0;
  font-size: clamp(28px, 3vw, 38px);
  font-weight: 600;
  line-height: 1.3;
  letter-spacing: -0.02em;
}

.auth-tagline em {
  color: #cfe0d5;
  font-style: normal;
}

.auth-desc {
  max-width: 30ch;
  margin: 16px 0 0;
  color: rgba(255, 255, 255, 0.68);
  font-size: 13.5px;
  line-height: 1.75;
}

/* ---------- 右侧表单区 ---------- */

.auth-panel {
  position: relative;
  display: flex;
  flex-direction: column;
  justify-content: center;
  padding: 48px 44px;
  background: #fff;
}

.auth-tabs {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  margin-bottom: 28px;
  padding: 4px;
  border-radius: 10px;
  background: #f3f4f2;
}

.auth-tab {
  padding: 10px 8px;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: var(--auth-muted);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  user-select: none;
  transition: color 0.18s ease, background 0.18s ease, box-shadow 0.18s ease;
}

.auth-tab:hover {
  color: var(--auth-accent-strong);
}

.auth-tab.is-active {
  color: var(--auth-accent-strong);
  background: #fff;
  box-shadow:
    0 1px 2px rgba(16, 50, 50, 0.08),
    0 2px 6px -2px rgba(16, 50, 50, 0.12);
}

.auth-tab:focus-visible {
  outline: 2px solid rgba(47, 107, 87, 0.55);
  outline-offset: 2px;
}

.auth-form {
  display: flex;
  flex-direction: column;
  animation: auth-fade 0.22s ease both;
}

.auth-title {
  margin: 0;
  color: #12201f;
  font-size: 26px;
  font-weight: 700;
  line-height: 1.25;
  letter-spacing: -0.03em;
}

.auth-subtitle {
  margin: 8px 0 22px;
  color: var(--auth-muted);
  font-size: 13px;
  line-height: 1.6;
}

.auth-form .error-notice {
  margin-bottom: 16px;
}

.auth-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-bottom: 16px;
}

.auth-field>label,
.auth-label-row>label {
  color: #33433f;
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
}

.auth-label-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}

.auth-link.auth-forgot {
  color: var(--auth-accent);
  font-size: 11.5px;
  font-weight: 500;
  line-height: 1.4;
}

.auth-success {
  margin: 0 0 16px;
  padding: 10px 12px;
  border-radius: 10px;
  background: #eef6f1;
  color: var(--auth-accent-strong);
  font-size: 12.5px;
  line-height: 1.55;
}

.auth-input {
  width: 100%;
  height: 48px;
  padding: 0 14px;
  border: 1px solid var(--auth-line);
  border-radius: 12px;
  outline: none;
  background: #fff;
  color: var(--auth-ink);
  font: inherit;
  font-size: 14px;
  transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
}

.auth-input::placeholder {
  color: #a9b5b2;
}

.auth-input:hover {
  border-color: #cfdad7;
}

.auth-input:focus {
  border-color: var(--auth-accent);
  background: #fff;
  box-shadow: 0 0 0 3px rgba(47, 107, 87, 0.14);
}

.auth-input:-webkit-autofill {
  -webkit-text-fill-color: var(--auth-ink);
  -webkit-box-shadow: 0 0 0 1000px #ffffff inset;
}

.auth-code-row {
  display: flex;
  gap: 8px;
}

.auth-code-row .auth-input {
  flex: 1;
  min-width: 0;
}

.auth-send-code {
  flex: none;
  height: 48px;
  padding: 0 14px;
  border: 1px solid #cfe0d6;
  border-radius: 12px;
  background: #f4f9f6;
  color: var(--auth-accent-strong);
  font: inherit;
  font-size: 12.5px;
  font-weight: 600;
  white-space: nowrap;
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease, opacity 0.16s ease;
}

.auth-send-code:hover:not(:disabled) {
  background: #e8f2ec;
  border-color: #b8d4c3;
}

.auth-send-code:focus-visible {
  outline: 2px solid rgba(47, 107, 87, 0.4);
  outline-offset: 2px;
}

.auth-send-code:disabled {
  opacity: 0.55;
  cursor: not-allowed;
}

.auth-hint {
  margin: -1px 0 0;
  color: #8a9996;
  font-size: 11.5px;
  line-height: 1.5;
}

.auth-submit {
  width: 100%;
  height: 48px;
  margin-top: 2px;
  border: 0;
  border-radius: 12px;
  color: #fff;
  background: var(--auth-accent);
  box-shadow: 0 10px 22px -18px rgba(35, 83, 67, 0.8);
  font: inherit;
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.02em;
  cursor: pointer;
  transition: transform 0.16s ease, box-shadow 0.16s ease, filter 0.16s ease;
}

.auth-submit:hover {
  background: var(--auth-accent-strong);
  box-shadow: 0 12px 24px -18px rgba(35, 83, 67, 0.9);
  transform: translateY(-1px);
}

.auth-submit:active {
  background: var(--auth-accent-strong);
  transform: translateY(0);
}

.auth-submit:focus-visible {
  outline: 3px solid rgba(47, 107, 87, 0.3);
  outline-offset: 2px;
}

.auth-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
  box-shadow: none;
  transform: none;
}

.auth-switch {
  margin: 20px 0 0;
  color: #7c8b88;
  font-size: 12.5px;
  text-align: center;
}

.auth-link {
  padding: 0;
  border: 0;
  background: none;
  color: var(--auth-accent-strong);
  font: inherit;
  font-weight: 600;
  cursor: pointer;
}

.auth-link:hover {
  color: #1c4236;
  text-decoration: underline;
  text-underline-offset: 3px;
}

/* ---------- 响应式 ---------- */

@media (max-width: 900px) {
  .auth-page {
    padding: 20px;
  }

  .auth-card {
    grid-template-columns: 1fr;
    width: min(100%, 540px);
    border-radius: 18px;
  }

  .auth-brand {
    padding: 26px 28px 24px;
  }

  .auth-brand-copy {
    margin-top: 30px;
  }

  .auth-tagline {
    font-size: 27px;
  }

  .auth-desc {
    max-width: 42ch;
    margin-top: 10px;
    font-size: 13px;
  }

  .auth-panel {
    padding: 30px 28px 34px;
  }

  .auth-tabs {
    margin-bottom: 24px;
  }
}

@media (max-width: 480px) {
  .auth-page {
    padding: 12px;
  }

  .auth-card {
    border-radius: 16px;
  }

  .auth-brand {
    padding: 22px 20px 20px;
  }

  .auth-tagline {
    font-size: 23px;
  }

  .auth-desc {
    display: none;
  }

  .auth-panel {
    padding: 24px 20px 28px;
  }

  .auth-title {
    font-size: 22px;
  }

  .auth-subtitle {
    margin-bottom: 20px;
  }

  .auth-tab {
    font-size: 12px;
  }
}

@media (max-height: 760px) and (min-width: 901px) {
  .auth-brand {
    padding: 32px 40px 26px;
  }

  .auth-brand-copy {
    margin-top: 36px;
  }

  .auth-tagline {
    font-size: 30px;
  }

  .auth-panel {
    padding: 34px 40px;
  }
}

/* ---------- 动效 ---------- */

@keyframes auth-rise {
  from {
    opacity: 0;
    transform: translateY(14px);
  }

  to {
    opacity: 1;
    transform: none;
  }
}

@keyframes auth-fade {
  from {
    opacity: 0;
    transform: translateY(4px);
  }

  to {
    opacity: 1;
    transform: none;
  }
}

@media (prefers-reduced-motion: reduce) {

  .auth-card,
  .auth-form {
    animation: none !important;
  }

  .auth-tab,
  .auth-input,
  .auth-submit {
    transition: none !important;
  }
}
</style>
