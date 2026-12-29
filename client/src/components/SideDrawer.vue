<script setup>

import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import AccountEditModal from './AccountEditModal.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http'
import { useChatStore } from '../stores/chat.js'
import { useStudentStore } from '../stores/student.js'
import { gradeLabel } from '../utils/students.js'

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'
const isOpen = defineModel()
const conversations = defineModel('conversations')
const props = defineProps({
  token: { type: String, default: '' },
})
const emit = defineEmits(['openMembershipPage', 'openCreditsPage', 'openOrdersPage', 'openMistakes', 'openKnowledgeGraph', 'openStudentSetup', 'selectConversation', 'logout'])
const chat = useChatStore()
const student = useStudentStore()

// 账号菜单（三个点）与编辑弹窗
const userMenuRef = ref(null)
const isUserMenuOpen = ref(false)
const settingsMode = ref('')
const toastMessage = ref('')
let toastTimer = null

const PLAN_LABELS = {
  free: '免费用户',
  plus: '进阶版',
  pro: '尊享版',
}

const user = ref(null)
const isUserLoading = ref(true)
const userError = ref('')

// 优先使用后端返回的 effective_membership，并兼容旧接口按到期时间判断
const effectivePlan = computed(() => {
  const current = user.value
  if (!current) return 'free'
  if (current.effective_membership) return current.effective_membership
  if (current.membership_plan === 'free') return 'free'

  // 兼容旧接口：没有 effective_membership 时按到期时间判断
  const expireAt = current.membership_expire_at
    ? new Date(current.membership_expire_at).getTime()
    : 0

  return expireAt > Date.now() ? current.membership_plan : 'free'
})

const credits = computed(() => {
  const value = Number(user.value?.credits)
  return Number.isFinite(value) ? value : null
})

const creditsText = computed(() => {
  if (credits.value === null) return ''
  return String(credits.value).replace(/\B(?=(\d{3})+(?!\d))/g, ',')
})

const planLabel = computed(
  () => PLAN_LABELS[effectivePlan.value] || effectivePlan.value || '免费用户',
)

const expireText = computed(() => {
  if (effectivePlan.value === 'free' || !user.value?.membership_expire_at) return ''

  const date = new Date(user.value.membership_expire_at)
  if (Number.isNaN(date.getTime())) return ''

  const pad = (value) => String(value).padStart(2, '0')
  return `${date.getFullYear()}.${pad(date.getMonth() + 1)}.${pad(date.getDate())} 到期`
})

// 头像缩写：英文取前两个字母，中文取第一个字；没有用户名时取手机号后两位
const userInitial = computed(() => {
  const username = (user.value?.username || '').trim()
  if (username) {
    const chars = Array.from(username)
    if (/^[A-Za-z]/.test(chars[0])) {
      return chars.slice(0, 2).join('').toUpperCase()
    }
    return chars[0]
  }

  const phone = (user.value?.phone_number || '').replace(/\s/g, '')
  return phone.slice(-2) || '?'
})

// 用户名允许为空：没有用户名时展示脱敏手机号，例如 138****1234
const displayName = computed(() => {
  const username = (user.value?.username || '').trim()
  if (username) return username

  const phone = (user.value?.phone_number || '').replace(/\s/g, '')
  if (phone.length >= 7) return `${phone.slice(0, 3)}****${phone.slice(-4)}`
  return phone || '我的账号'
})

async function loadUser() {
  isUserLoading.value = true
  userError.value = ''

  try {
    const res = await fetchApi(`${baseUrl}/auth/me`, {
      headers: {
        'Authorization': `Bearer ${props.token}`,
      },
    })
    if (!res.ok) {
      throw new Error(await readError(res, '加载用户信息失败'))
    }
    user.value = await res.json()
  } catch (error) {
    console.error(error)
    user.value = null
    userError.value = toErrorMessage(error, '加载用户信息失败')
  } finally {
    isUserLoading.value = false
  }
}

function selectConversation(id, conversationTitle) {
  chat.selectConversation(id, conversationTitle)
  emit('selectConversation', id)
  if (window.innerWidth <= 900) {
    isOpen.value = false
  }
}

const isLoading = ref(true)
const loadError = ref('')
// 切换学生时旧请求可能晚返回，用序号丢弃过期结果
let conversationSeq = 0

async function loadConversations() {
  const studentId = student.currentStudentId
  const seq = ++conversationSeq

  if (studentId === null || studentId === undefined) {
    conversations.value = []
    loadError.value = ''
    isLoading.value = false
    return
  }

  isLoading.value = true
  loadError.value = ''
  try {
    const params = new URLSearchParams({ student_id: String(studentId) })
    const res = await fetchApi(`${baseUrl}/conversations/?${params.toString()}`, {
      method: 'get',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${props.token}`
      },
    })
    if (!res.ok) {
      throw new Error(await readError(res, '加载对话列表失败'))
    }
    const data = await res.json()
    if (seq !== conversationSeq) return
    conversations.value = Array.isArray(data?.conversations) ? data.conversations : []
  } catch (err) {
    if (seq !== conversationSeq) return
    console.error(err)
    loadError.value = toErrorMessage(err, '加载对话列表失败')
  } finally {
    if (seq === conversationSeq) isLoading.value = false
  }
}

onMounted(() => {
  loadConversations()
  loadUser()
  document.addEventListener('pointerdown', onDocumentPointerDown)
  document.addEventListener('keydown', onDocumentKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown)
  document.removeEventListener('keydown', onDocumentKeydown)
  clearTimeout(toastTimer)
})

// 切换学生后，历史对话需要重新按新学生加载
watch(
  () => student.currentStudentId,
  () => loadConversations(),
)

// 每次重新展开侧栏时刷新会员信息，升级会员后回来能看到新等级
watch(isOpen, (open) => {
  if (open) {
    loadUser()
  } else {
    isUserMenuOpen.value = false
    settingsMode.value = ''
  }
})

function toggleUserMenu() {
  isUserMenuOpen.value = !isUserMenuOpen.value
}

function openSettings(mode) {
  isUserMenuOpen.value = false
  settingsMode.value = mode
}

function openCreditsPage() {
  isUserMenuOpen.value = false
  emit('openCreditsPage')
}

function openOrdersPage() {
  isUserMenuOpen.value = false
  emit('openOrdersPage')
}

function logoutFromMenu() {
  isUserMenuOpen.value = false
  emit('logout')
}

function showToast(message) {
  toastMessage.value = message
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => {
    toastMessage.value = ''
  }, 2600)
}

function onAccountSaved(payload) {
  if (payload?.type === 'username') {
    if (user.value) user.value = { ...user.value, username: payload.username }
    showToast('用户名已更新')
  } else if (payload?.type === 'password') {
    const wasSet = Boolean(user.value?.has_password)
    if (user.value) user.value = { ...user.value, has_password: true }
    showToast(wasSet ? '密码已修改' : '密码已设置')
  }
  settingsMode.value = ''
}

// 点击菜单外部时收起
function onDocumentPointerDown(event) {
  if (!isUserMenuOpen.value) return
  if (userMenuRef.value && !userMenuRef.value.contains(event.target)) {
    isUserMenuOpen.value = false
  }
}

function onDocumentKeydown(event) {
  if (event.key !== 'Escape') return
  if (settingsMode.value) {
    settingsMode.value = ''
  } else if (isUserMenuOpen.value) {
    isUserMenuOpen.value = false
  }
}
</script>

<template>
  <aside id="app-sidebar" class="drawer-box" :class="{ open: isOpen }" aria-label="对话记录">
    <div class="drawer-content">
      <header class="drawer-header">
        <div class="drawer-brand">
          <span class="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
              stroke-linejoin="round">
              <path d="M21 15a2 2 0 0 1-2 2H8l-4 3V5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2z" />
              <path d="M8 9h8M8 12.5h5" />
            </svg>
          </span>
          <div class="brand-copy">
            <strong>启问</strong>
          </div>
        </div>
        <button class="close-btn" type="button" aria-label="收起侧栏" @click="isOpen = false">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
            stroke-linecap="round" stroke-linejoin="round">
            <path d="m15 18-6-6 6-6"></path>
          </svg>
        </button>
      </header>

      <div ref="userMenuRef" class="drawer-user-wrap">
        <div v-if="isUserLoading" class="drawer-user is-loading" aria-live="polite">
          <div class="drawer-user-main">
            <span class="drawer-user-avatar">…</span>
            <div class="drawer-user-copy">
              <strong class="drawer-user-name">加载中…</strong>
              <span class="drawer-user-expire">正在获取用户信息</span>
            </div>
          </div>
        </div>

        <div v-else-if="user" class="drawer-user" :class="`plan-${effectivePlan}`">
          <div class="drawer-user-main">
            <span class="drawer-user-avatar">{{ userInitial }}</span>
            <div class="drawer-user-copy">
              <span class="drawer-user-name-row">
                <strong class="drawer-user-name" :title="displayName">{{ displayName }}</strong>
                <span class="drawer-user-plan" :class="`is-${effectivePlan}`">{{ planLabel }}</span>
              </span>
              <span v-if="expireText" class="drawer-user-expire">{{ expireText }}</span>
            </div>
            <button class="drawer-user-more" type="button" aria-haspopup="menu" :aria-expanded="isUserMenuOpen"
              aria-label="账号菜单" title="账号菜单" @click="toggleUserMenu">
              <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                <circle cx="5" cy="12" r="1.7" />
                <circle cx="12" cy="12" r="1.7" />
                <circle cx="19" cy="12" r="1.7" />
              </svg>
            </button>
          </div>
          <div v-if="credits !== null" class="drawer-user-credits" :title="`积分余额 ${creditsText}`">
            <span>积分余额</span>
            <strong class="drawer-user-credits-value">{{ creditsText }}</strong>
          </div>

          <div v-if="student.currentStudent" class="drawer-user-student">
            <div class="drawer-user-student-copy">
              <span class="drawer-user-student-label">当前学生</span>
              <strong class="drawer-user-student-name">{{ student.currentStudent.name || '未命名学生' }}</strong>
              <span class="drawer-user-student-meta">
                {{ gradeLabel(student.currentStudent.grade) }} · {{ student.currentStudent.region }}
              </span>
            </div>
            <button class="drawer-user-student-switch" type="button" @click="emit('openStudentSetup')">
              切换 / 添加
            </button>
          </div>
        </div>

        <div v-else class="drawer-user is-error" :title="userError">
          <div class="drawer-user-main">
            <span class="drawer-user-avatar">!</span>
            <div class="drawer-user-copy">
              <strong class="drawer-user-name">用户信息加载失败</strong>
              <button class="drawer-user-retry" type="button" @click="loadUser">重试</button>
            </div>
            <button class="drawer-user-more" type="button" aria-haspopup="menu" :aria-expanded="isUserMenuOpen"
              aria-label="账号菜单" title="账号菜单" @click="toggleUserMenu">
              <svg viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                <circle cx="5" cy="12" r="1.7" />
                <circle cx="12" cy="12" r="1.7" />
                <circle cx="19" cy="12" r="1.7" />
              </svg>
            </button>
          </div>
        </div>

        <Transition name="user-menu">
          <div v-if="isUserMenuOpen" class="drawer-user-menu" role="menu" aria-label="账号设置">
            <template v-if="user">
              <button class="drawer-user-menu-item" type="button" role="menuitem" @click="openSettings('username')">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                  stroke-linejoin="round" aria-hidden="true">
                  <circle cx="12" cy="8" r="3.6" />
                  <path d="M5 20a7 7 0 0 1 14 0" />
                </svg>
                <span>修改用户名</span>
              </button>
              <button class="drawer-user-menu-item" type="button" role="menuitem" @click="openSettings('password')">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                  stroke-linejoin="round" aria-hidden="true">
                  <rect x="5" y="10.5" width="14" height="9.5" rx="2.2" />
                  <path d="M8 10.5V7.8a4 4 0 0 1 8 0v2.7M12 14v2.5" />
                </svg>
                <span>{{ user.has_password ? '修改密码' : '设置密码' }}</span>
              </button>
              <button class="drawer-user-menu-item" type="button" role="menuitem" @click="openCreditsPage">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                  stroke-linejoin="round" aria-hidden="true">
                  <circle cx="12" cy="12" r="8.5" />
                  <path d="M12 7.5v9M14.6 9.6c-.6-.8-1.5-1.2-2.6-1.2-1.5 0-2.6.8-2.6 1.9 0 2.6 5.2 1.2 5.2 3.8 0 1.1-1.1 1.9-2.6 1.9-1.1 0-2-.4-2.6-1.2" />
                </svg>
                <span>积分明细</span>
              </button>
              <button class="drawer-user-menu-item" type="button" role="menuitem" @click="openOrdersPage">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                  stroke-linejoin="round" aria-hidden="true">
                  <path d="M6 3h12a1 1 0 0 1 1 1v17l-3-2-2 2-2-2-2 2-3-2V4a1 1 0 0 1 1-1Z" />
                  <path d="M9 8h6M9 12h6M9 16h3" />
                </svg>
                <span>订单记录</span>
              </button>
              <span class="drawer-user-menu-sep" role="separator" aria-hidden="true"></span>
            </template>
            <button class="drawer-user-menu-item is-danger" type="button" role="menuitem" @click="logoutFromMenu">
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
                stroke-linejoin="round" aria-hidden="true">
                <path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4" />
                <path d="m16 17 5-5-5-5" />
                <path d="M21 12H9" />
              </svg>
              <span>退出登录</span>
            </button>
          </div>
        </Transition>
      </div>

      <button class="new-btn membership-entry-btn" type="button" @click="emit('openMembershipPage')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
          stroke-linejoin="round" aria-hidden="true">
          <path d="M4 18h16M5 8l4 3 3-5 3 5 4-3-2 8H7L5 8Z" />
        </svg>
        <span>升级会员</span>
      </button>

      <div class="drawer-feature-nav">
        <button class="drawer-feature-btn" type="button" @click="emit('openKnowledgeGraph')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <circle cx="6" cy="6" r="2.5" />
            <circle cx="18" cy="7" r="2.5" />
            <circle cx="12" cy="18" r="2.5" />
            <path d="m8.4 6.5 7.1.4M7.4 8.1l3.3 7.8M16.7 9.1l-3.3 6.7" />
          </svg>
          <span>知识图谱</span>
        </button>

        <button class="drawer-feature-btn" type="button" @click="emit('openMistakes')">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <path d="M12 3a6 6 0 0 0-3.6 10.8c.6.4 1 1.1 1 1.9V17h5.2v-1.3c0-.8.4-1.5 1-1.9A6 6 0 0 0 12 3Z" />
            <path d="M9.5 20.5h5" />
          </svg>
          <span>出错记录</span>
        </button>
      </div>

      <div class="drawer-section-head">
        <span>历史对话</span>
        <span v-if="conversations && conversations.length" class="history-count">{{ conversations.length }}</span>
      </div>

      <div class="history-list">
        <template v-if="isLoading">
          <div v-for="n in 4" :key="n" class="history-skeleton" aria-hidden="true"></div>
        </template>

        <div v-else-if="loadError" class="history-error">
          <ErrorNotice title="没能加载对话记录" :message="loadError" @dismiss="loadError = ''" />
          <button class="retry-btn" type="button" @click="loadConversations">再试一次</button>
        </div>

        <p v-else-if="!conversations || !conversations.length" class="history-empty">
          还没有对话。点击「新对话」，上传题目照片开始。
        </p>

        <template v-else>
          <button v-for="conversation in conversations" :key="conversation.id" type="button" class="history-item"
            :class="{ active: chat.currentConversationId === conversation.id }" :title="conversation.title || '未命名对话'"
            @click="selectConversation(conversation.id, conversation.title)">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
              stroke-linejoin="round" aria-hidden="true">
              <path d="M21 15a2 2 0 0 1-2 2H8l-4 3V5a2 2 0 0 1 2-2h13a2 2 0 0 1 2 2z" />
            </svg>
            <span class="history-title">{{ conversation.title || '未命名对话' }}</span>
          </button>
        </template>
      </div>
    </div>

    <AccountEditModal v-if="settingsMode" :mode="settingsMode" :token="token" :current-username="user?.username || ''"
      :has-password="Boolean(user?.has_password)" @close="settingsMode = ''" @saved="onAccountSaved" />

    <Teleport to="body">
      <Transition name="app-toast">
        <div v-if="toastMessage" class="app-toast" role="status" aria-live="polite">{{ toastMessage }}</div>
      </Transition>
    </Teleport>
  </aside>
</template>
