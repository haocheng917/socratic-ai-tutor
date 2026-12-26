<script setup>
import Chat from './components/Chat.vue'
import SideDrawer from './components/SideDrawer.vue'
import AuthPage from './components/AuthPage.vue'
import PasswordSetup from './components/PasswordSetup.vue'
import StudentSetup from './components/StudentSetup.vue'
import { onBeforeUnmount, ref, watch } from 'vue'
import { useChatStore } from './stores/chat'
import { useAuthStore } from './stores/auth'
import { useStudentStore } from './stores/student'
import { onUnauthorized } from './utils/http'
import MembershipPage from './components/MembershipPage.vue'
import KnowledgeGapsPage from './components/KnowledgeGapsPage.vue'
import KnowledgeGraphPage from './components/KnowledgeGraphPage.vue'

const chat = useChatStore()
const auth = useAuthStore()
const student = useStudentStore()
const isDrawerOpen = ref(window.innerWidth > 900)
const conversations = ref([])
const chatKey = ref(0)
const showMembership = ref(false)
const showKnowledgeGaps = ref(false)
// 知识图谱是登录后的首页
const showKnowledgeGraph = ref(true)
const showStudentManager = ref(false)
// 登录接口返回 need_password_setup 时弹出的设置密码提示
const showPasswordSetup = ref(false)

function resetSession() {
  showMembership.value = false
  showKnowledgeGaps.value = false
  showKnowledgeGraph.value = false
  showStudentManager.value = false
  conversations.value = []
  showPasswordSetup.value = false
  chat.reset()
  chatKey.value += 1
}

// 学生信息是导师功能的前置条件：登录后先拉取学生列表，没有学生就先登记。
// 首次加载保留本地记住的当前学生，切换账号或退出登录时再清空。
watch(
  () => auth.token,
  (token, previous) => {
    showStudentManager.value = false
    if (previous !== undefined) student.reset()
    if (token) student.load(token)
  },
  { immediate: true },
)

function onLogin(result) {
  // 兼容旧调用：直接传 token 字符串
  const token = typeof result === 'string' ? result : result?.token
  if (!token) return

  auth.setToken(token)
  resetSession()
  landOnHome()
  isDrawerOpen.value = window.innerWidth > 900

  const needPasswordSetup = Boolean(result && typeof result === 'object' && result.needPasswordSetup)
  auth.setNeedPasswordSetup(needPasswordSetup)
  showPasswordSetup.value = needPasswordSetup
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
  showKnowledgeGaps.value = false
  showKnowledgeGraph.value = false
  chat.resetConversation()
  chatKey.value += 1
}

// 回到首页（知识图谱），并收起其他占据主区域的页面
function landOnHome() {
  showMembership.value = false
  showKnowledgeGaps.value = false
  showKnowledgeGraph.value = true
}

// 知识薄弱点占据右侧主区域；手机上顺手收起抽屉
function openKnowledgeGaps() {
  showKnowledgeGaps.value = true
  showKnowledgeGraph.value = false
  if (window.innerWidth <= 900) {
    isDrawerOpen.value = false
  }
}

// 知识图谱占据右侧主区域；与知识薄弱点互斥，手机上顺手收起抽屉
function openKnowledgeGraph() {
  showKnowledgeGraph.value = true
  showKnowledgeGaps.value = false
  if (window.innerWidth <= 900) {
    isDrawerOpen.value = false
  }
}

// 从知识薄弱点 / 知识图谱切回某段历史对话时，主区域要回到对话界面
function onSelectConversation() {
  showKnowledgeGaps.value = false
  showKnowledgeGraph.value = false
}

// 点击薄弱点 / 知识点关联的对话标题，直接跳到对应的对话
function openConversationFromPanel(conversation) {
  if (!conversation?.id) return
  chat.selectConversation(conversation.id, conversation.title)
  showKnowledgeGaps.value = false
  showKnowledgeGraph.value = false
  if (window.innerWidth <= 900) {
    isDrawerOpen.value = false
  }
}

function openMembership() {
  showKnowledgeGaps.value = false
  showMembership.value = true
}

// 从侧栏打开学生信息弹窗，可切换当前学生或添加新学生
function openStudentManager() {
  if (!student.hasStudents) return
  showStudentManager.value = true
}

// 切换或新增学生后，之前的对话是按旧学生信息开始的；
// 清空对话状态并回到新学生的知识图谱首页
function onStudentChanged() {
  showStudentManager.value = false
  chat.resetConversation()
  chatKey.value += 1
  landOnHome()
}

// 用户从侧栏主动设置密码
function openPasswordSetup() {
  if (!auth.needPasswordSetup) return
  showPasswordSetup.value = true
}

function closePasswordSetup() {
  showPasswordSetup.value = false
}

function onPasswordSetupCompleted() {
  showPasswordSetup.value = false
  auth.setNeedPasswordSetup(false)
}

// 从侧栏账号菜单设置 / 修改密码后，同步清除「设置密码」提醒
function onPasswordUpdated() {
  showPasswordSetup.value = false
  auth.setNeedPasswordSetup(false)
}
</script>

<template>
  <PasswordSetup v-if="auth.token && showPasswordSetup" :token="auth.token"
    @completed="onPasswordSetupCompleted" @skipped="closePasswordSetup" />

  <MembershipPage v-if="auth.token && showMembership" @close="showMembership = false" />
  <AuthPage v-else-if="!auth.token" :notice="auth.notice" @login-success="onLogin" />

  <div v-else-if="!student.loaded" class="student-gate" aria-live="polite">
    <div class="student-gate-card">
      <template v-if="student.error">
        <p class="student-gate-title">没能加载学生信息</p>
        <p class="student-gate-text">{{ student.error }}</p>
        <button class="retry-btn" type="button" @click="student.load(auth.token)">再试一次</button>
      </template>
      <template v-else>
        <span class="spinner" aria-hidden="true"></span>
        <p class="student-gate-title">正在加载学生信息…</p>
      </template>
    </div>
  </div>

  <StudentSetup v-else-if="!student.hasStudents" :token="auth.token" :closable="false"
    @changed="onStudentChanged" />

  <div v-else class="layout-container">
    <SideDrawer v-model="isDrawerOpen" v-model:conversations="conversations" :token="auth.token"
      :need-password-setup="auth.needPasswordSetup" @openMembershipPage="openMembership"
      @openKnowledgeGaps="openKnowledgeGaps" @openPasswordSetup="openPasswordSetup"
      @openKnowledgeGraph="openKnowledgeGraph"
      @passwordUpdated="onPasswordUpdated" @selectConversation="onSelectConversation"
      @openStudentSetup="openStudentManager" @logout="onLogout" />

    <div class="drawer-backdrop" :class="{ visible: isDrawerOpen }" aria-hidden="true" @click="isDrawerOpen = false">
    </div>

    <div class="main-content">
      <div v-show="!showKnowledgeGaps && !showKnowledgeGraph" class="chat-pane">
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

          <button class="new-btn membership-entry-btn" type="button" @click="openMembership">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
              stroke-linejoin="round" aria-hidden="true">
              <path d="M4 18h16M5 8l4 3 3-5 3 5 4-3-2 8H7L5 8Z" />
            </svg>
            <span>升级会员</span>
          </button>
        </header>

        <Chat :key="chatKey" :token="auth.token" v-model="conversations" />
      </div>

      <KnowledgeGapsPage v-if="showKnowledgeGaps" :token="auth.token" :conversations="conversations"
        @close="showKnowledgeGaps = false" @toggleDrawer="isDrawerOpen = !isDrawerOpen"
        @openConversation="openConversationFromPanel" />

      <KnowledgeGraphPage v-if="showKnowledgeGraph" :token="auth.token" :student-id="student.currentStudentId"
        @newConversation="startNewChat" @toggleDrawer="isDrawerOpen = !isDrawerOpen"
        @openConversation="openConversationFromPanel" />
    </div>
  </div>

  <StudentSetup v-if="auth.token && student.hasStudents && showStudentManager" :token="auth.token"
    :closable="true" @close="showStudentManager = false" @changed="onStudentChanged" />
</template>
