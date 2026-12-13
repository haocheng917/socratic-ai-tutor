<!--
  登录后设置密码
  - 手机号验证码首次登录会自动创建账号，此时还没有密码
  - 后端返回 need_password_setup 时弹出；用户名允许为空，不提示补全
-->

<script setup>
import { ref } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http'

const props = defineProps({
  token: { type: String, required: true },
})

const emit = defineEmits(['completed', 'skipped'])
const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

const newPassword = ref('')
const confirmPassword = ref('')
const errorMessage = ref('')
const isSaving = ref(false)

function validate() {
  if (newPassword.value.length < 8 || newPassword.value.length > 32) {
    errorMessage.value = '密码长度应为 8–32 位'
    return false
  }
  if (newPassword.value !== confirmPassword.value) {
    errorMessage.value = '两次输入的密码不一致'
    return false
  }
  return true
}

async function save() {
  if (isSaving.value || !validate()) return

  errorMessage.value = ''
  isSaving.value = true
  try {
    const res = await fetchApi(`${baseUrl}/auth/password`, {
      method: 'PATCH',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${props.token}`,
      },
      // 首次设置密码不需要旧密码
      body: JSON.stringify({ new_password: newPassword.value }),
    })
    if (!res.ok) {
      throw new Error(await readError(res, '保存密码失败'))
    }
    emit('completed')
  } catch (error) {
    errorMessage.value = toErrorMessage(error, '保存密码失败')
  } finally {
    isSaving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div class="setup-overlay" role="dialog" aria-modal="true" aria-labelledby="setup-title">
      <div class="setup-card">
        <header class="setup-head">
          <span class="setup-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
              stroke-linejoin="round">
              <rect x="5" y="10.5" width="14" height="9.5" rx="2.2" />
              <path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7M12 14v2.5" />
            </svg>
          </span>
          <div>
            <h2 id="setup-title" class="setup-title">设置密码</h2>
            <p class="setup-subtitle">设置密码后，下次也可以使用「手机号 / 用户名 + 密码」登录。</p>
          </div>
        </header>

        <form class="setup-form" @submit.prevent="save">
          <ErrorNotice v-if="errorMessage" title="" :message="errorMessage" @dismiss="errorMessage = ''" />

          <div class="setup-field">
            <label for="setup-password">密码</label>
            <input v-model="newPassword" id="setup-password" class="setup-input" type="password" name="newPassword"
              placeholder="请设置 8–32 位密码" autocomplete="new-password" minlength="8" maxlength="32" required />
          </div>

          <div class="setup-field">
            <label for="setup-confirm">确认密码</label>
            <input v-model="confirmPassword" id="setup-confirm" class="setup-input" type="password"
              name="confirmPassword" placeholder="请再次输入密码" autocomplete="new-password" minlength="8"
              maxlength="32" required />
          </div>

          <div class="setup-actions">
            <button class="setup-skip" type="button" :disabled="isSaving" @click="emit('skipped')">
              稍后再说
            </button>
            <button class="setup-submit" type="submit" :disabled="isSaving">
              {{ isSaving ? '保存中…' : '保存' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.setup-overlay {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(18, 32, 31, 0.45);
  backdrop-filter: blur(3px);
  animation: setup-fade 0.2s ease both;
}

.setup-card {
  width: min(100%, 420px);
  max-height: calc(100dvh - 40px);
  overflow-y: auto;
  padding: 28px;
  border: 1px solid #e5e7e3;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 24px 60px -28px rgba(18, 32, 31, 0.45);
  color: #1f2421;
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", system-ui, -apple-system, sans-serif;
  animation: setup-rise 0.24s cubic-bezier(0.22, 0.8, 0.3, 1) both;
}

.setup-head {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 20px;
}

.setup-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: #eef6f1;
  color: #2f6b57;
}

.setup-icon svg {
  width: 23px;
  height: 23px;
}

.setup-title {
  margin: 0;
  font-size: 21px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.setup-subtitle {
  margin: 6px 0 0;
  color: #6a706b;
  font-size: 13px;
  line-height: 1.6;
}

.setup-form {
  display: flex;
  flex-direction: column;
}

.setup-form :deep(.error-notice) {
  margin-bottom: 16px;
}

.setup-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-bottom: 16px;
}

.setup-field>label {
  color: #33433f;
  font-size: 12.5px;
  font-weight: 600;
}

.setup-input {
  width: 100%;
  height: 46px;
  padding: 0 14px;
  border: 1px solid #e5e7e3;
  border-radius: 11px;
  outline: none;
  background: #fff;
  color: #1f2421;
  font: inherit;
  font-size: 14px;
  transition: border-color 0.18s ease, box-shadow 0.18s ease;
}

.setup-input::placeholder {
  color: #a9b5b2;
}

.setup-input:focus {
  border-color: #2f6b57;
  box-shadow: 0 0 0 3px rgba(47, 107, 87, 0.14);
}

.setup-actions {
  display: flex;
  gap: 10px;
  margin-top: 4px;
}

.setup-skip,
.setup-submit {
  height: 46px;
  border-radius: 11px;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease, opacity 0.16s ease;
}

.setup-skip {
  flex: 1;
  border: 1px solid #e5e7e3;
  background: #fff;
  color: #6a706b;
}

.setup-skip:hover:not(:disabled) {
  border-color: #cfdad7;
  background: #f7f9f8;
}

.setup-submit {
  flex: 1.4;
  border: 0;
  background: #2f6b57;
  color: #fff;
}

.setup-submit:hover:not(:disabled) {
  background: #245444;
}

.setup-skip:focus-visible,
.setup-submit:focus-visible {
  outline: 3px solid rgba(47, 107, 87, 0.3);
  outline-offset: 2px;
}

.setup-skip:disabled,
.setup-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@keyframes setup-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes setup-rise {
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
  .setup-card {
    padding: 22px 20px;
  }

  .setup-title {
    font-size: 19px;
  }
}

@media (prefers-reduced-motion: reduce) {

  .setup-overlay,
  .setup-card {
    animation: none;
  }
}
</style>
