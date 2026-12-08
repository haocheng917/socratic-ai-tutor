import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

const TOKEN_KEY = 'token'
const NEED_PASSWORD_KEY = 'need_password_setup'

// 登录态集中放在这里：组件只读 auth.token，
// 退出登录或 token 失效时统一清空，界面会自动回到登录页。
export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) || '')
  // 回到登录页时要展示的提示，例如「登录状态已失效」
  const notice = ref('')
  // 手机号自动注册的账号还没有密码，登录后需要提示设置；
  // 标记持久化，刷新页面后侧栏仍能提供入口
  const needPasswordSetup = ref(localStorage.getItem(NEED_PASSWORD_KEY) === '1')

  const isAuthenticated = computed(() => Boolean(token.value))

  function setToken(accessToken) {
    token.value = typeof accessToken === 'string' ? accessToken : ''
    notice.value = ''

    if (token.value) {
      localStorage.setItem(TOKEN_KEY, token.value)
    } else {
      localStorage.removeItem(TOKEN_KEY)
    }
  }

  function setNeedPasswordSetup(value) {
    needPasswordSetup.value = Boolean(value)
    if (needPasswordSetup.value) {
      localStorage.setItem(NEED_PASSWORD_KEY, '1')
    } else {
      localStorage.removeItem(NEED_PASSWORD_KEY)
    }
  }

  // reason 为空表示用户主动退出，非空用于说明被动失效的原因
  function logout(reason = '') {
    token.value = ''
    notice.value = reason
    localStorage.removeItem(TOKEN_KEY)
    setNeedPasswordSetup(false)
  }

  return {
    token,
    notice,
    needPasswordSetup,
    isAuthenticated,
    setToken,
    setNeedPasswordSetup,
    logout,
  }
})
