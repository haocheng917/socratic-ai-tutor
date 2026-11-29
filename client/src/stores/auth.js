import { defineStore } from 'pinia'
import { computed, ref } from 'vue'

const TOKEN_KEY = 'token'

// 登录态集中放在这里：组件只读 auth.token，
// 退出登录或 token 失效时统一清空，界面会自动回到登录页。
export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem(TOKEN_KEY) || '')
  // 回到登录页时要展示的提示，例如「登录状态已失效」
  const notice = ref('')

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

  // reason 为空表示用户主动退出，非空用于说明被动失效的原因
  function logout(reason = '') {
    token.value = ''
    notice.value = reason
    localStorage.removeItem(TOKEN_KEY)
  }

  return {
    token,
    notice,
    isAuthenticated,
    setToken,
    logout,
  }
})
