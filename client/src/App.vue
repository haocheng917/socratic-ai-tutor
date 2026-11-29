<script setup>
import Chat from './components/Chat.vue'
import SideDrawer from './components/SideDrawer.vue'
import AuthPage from './components/AuthPage.vue'
import { onBeforeUnmount, ref } from 'vue'
import { useChatStore } from './stores/chat'
import { useAuthStore } from './stores/auth'
import { onUnauthorized } from './utils/http'
import MembershipPage from './components/MembershipPage.vue'

const chat = useChatStore()
const auth = useAuthStore()
const isDrawerOpen = ref(window.innerWidth > 900)
const conversations = ref([])
const chatKey = ref(0)
const showMembership = ref(false)

function resetSession() {
  showMembership.value = false
  conversations.value = []
  chat.reset()
  chatKey.value += 1
}

function onLogin(accessToken) {
  auth.setToken(accessToken)
  resetSession()
  isDrawerOpen.value = window.innerWidth > 900
}

// 主动退出：清掉本地 token，界面会自动切回登录页
function onLogout() {
  auth.logout()
  resetSession()
  isDrawerOpen.value = false
}

// 任意接口返回 401（token 过期、被删除）时自动退出并回到登录页
const stopUnauthorized = onUnauthorized(() => {
  if (!auth.isAuthenticated) return
  auth.logout('登录状态已失效，请重新登录')
  resetSession()
  isDrawerOpen.value = false
})

onBeforeUnmount(stopUnauthorized)

function startNewChat() {
  chat.resetConversation()
  chatKey.value += 1
}

</script>

<template>
  <MembershipPage v-if="auth.token && showMembership" @close="showMembership = false" />
  <AuthPage v-else-if="!auth.token" :notice="auth.notice" @login-success="onLogin" />

  <div v-else class="layout-container">
    <SideDrawer v-model="isDrawerOpen" v-model:conversations="conversations" :token="auth.token"
      @openMembershipPage="showMembership = true" @logout="onLogout" />

    <div class="drawer-backdrop" :class="{ visible: isDrawerOpen }" aria-hidden="true" @click="isDrawerOpen = false">
    </div>

    <div class="main-content">
      <header class="top-bar">
        <button class="icon-btn menu-btn" type="button" :aria-expanded="isDrawerOpen" aria-controls="app-sidebar"
          aria-label="切换对话列表" @click="isDrawerOpen = !isDrawerOpen">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
            stroke-linecap="round" stroke-linejoin="round">
            <path d="M4 7h16M4 12h16M4 17h10"></path>
          </svg>
        </button>

        <div class="top-bar-title">
          <h1 class="title">{{ chat.title }}</h1>
        </div>

        <button class="new-btn" type="button" @click="startNewChat">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
            stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M12 5v14M5 12h14"></path>
          </svg>
          <span>新对话</span>
        </button>

        <button class="new-btn membership-entry-btn" type="button" @click="showMembership = true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <path d="M4 18h16M5 8l4 3 3-5 3 5 4-3-2 8H7L5 8Z" />
          </svg>
          <span>升级会员</span>
        </button>
      </header>

      <Chat :key="chatKey" :token="auth.token" v-model="conversations" />
    </div>
  </div>
</template>
