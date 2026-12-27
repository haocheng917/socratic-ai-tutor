<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { renderMarkdown } from '../utils/markdown'
import { useChatStore } from '../stores/chat'
import { useStudentStore } from '../stores/student'
import { fetchApi, readError, toErrorMessage } from '../utils/http'
import { compressImage } from '../utils/image'
import { streamChat } from '../utils/chatStream'
import { buildQuizAnswerMessage, normalizeEventMessage } from '../utils/chatEvents'
import {
  base64ToBytes,
  mergeChunksToObjectUrl,
  pcmChunksToWavObjectUrl,
  TtsAudioPlayer,
} from '../utils/ttsAudio'
import ErrorNotice from './ErrorNotice.vue'
import QuizCard from './QuizCard.vue'

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

const chat = useChatStore()
const student = useStudentStore()

const props = defineProps({
  token: { type: String, default: '' },
  initialTutorMode: { type: String, default: '' },
  initialMessage: { type: String, default: '' },
})
const emit = defineEmits(['initialMessageConsumed'])
const appConversations = defineModel()

const isSending = ref(false)
const isUploading = ref(false)
const uploadError = ref('')
const sendError = ref('')
const historyError = ref('')
const showNextStepHint = ref(true)
const isLoadingHistory = ref(false)
const inputMessage = ref('')
// 已上传、等待随下一条消息一起发送的图片
const attachedImage = ref(null)
const chatBody = ref(null)
const inputEl = ref(null)
const playingAudioUrl = ref('')
// 默认关闭 TTS，只有用户显式开启过自动朗读才会请求音频
const autoRead = ref(localStorage.getItem('autoRead') === '1')
const audioPlayer = new TtsAudioPlayer()

audioPlayer.onended = () => {
  playingAudioUrl.value = ''
}

// 组件内创建过的 blob URL，卸载或切会话时统一释放，避免音频内存泄漏
const audioUrls = new Set()

// 新建对话时选择教学方式，只有第一次 /tutor/start 会用到
const tutorModes = [
  { value: 'socratic', label: '苏格拉底式', hint: '用提问一步步引导你思考，不急着给答案。' },
  { value: 'direct', label: '直接讲解', hint: '直接讲清知识点和解题步骤，随时可以追问。' },
  { value: 'learning', label: '学习知识点', hint: '系统讲解一个知识点的定义、原理和用法。' },
  { value: 'training', label: '专项训练', hint: '围绕知识点出题，你作答后我再讲解和继续出题。' },
  { value: 'correction', label: '题目批改', hint: '上传作业或解题过程，我帮你找出错误并讲解。' },
  { value: 'analysis', label: '作业分析', hint: '上传作业或整张试卷，我帮你分析错题、知识漏洞和学习建议。' },
  { value: 'custom', label: '自由教学', hint: '由你来定：写下希望的教学节奏、讲解深度和回答风格。' },
]
const tutorMode = ref('socratic')
const activeMode = computed(
  () => tutorModes.find((mode) => mode.value === tutorMode.value) || tutorModes[0],
)
const GUIDE_STEPS = {
  socratic: ['拍照或上传题目（也可以直接打字）', '我先问你一个问题', '你在下方回答，我继续追问'],
  direct: ['拍照或上传题目（也可以直接打字）', '我直接讲解思路', '你随时追问细节'],
  learning: ['拍照或上传知识点（也可以直接打字）', '我系统讲解知识点', '你随时追问细节'],
  training: ['拍照或上传题目（也可以直接打字）', '我出题让你练习', '你作答后我继续出题'],
  correction: ['拍照或上传作业（也可以直接打字）', '我批改并指出问题', '你订正后我再检查'],
  analysis: ['拍照或上传作业（或整张试卷）', '我逐题分析并找出知识漏洞', '你追问或按建议继续练习'],
  custom: ['写下你希望我怎样教你', '我按你的要求讲解', '随时补充或调整要求'],
}
const guideSteps = computed(() => GUIDE_STEPS[tutorMode.value] || GUIDE_STEPS.socratic)

// 单选滑块支持左右方向键切换，和原生 radio 的行为保持一致
function onModeKeydown(event) {
  if (event.key !== 'ArrowLeft' && event.key !== 'ArrowRight') return
  event.preventDefault()
  const current = tutorModes.findIndex((mode) => mode.value === tutorMode.value)
  const next = (current + (event.key === 'ArrowRight' ? 1 : -1) + tutorModes.length) % tutorModes.length
  tutorMode.value = tutorModes[next].value
  event.currentTarget
    .closest('.mode-switch')
    ?.querySelectorAll('.mode-option')[next]
    ?.focus()
}

// 流式回复：streamText 是正在接收的内容，streamingConversationId 标记它属于哪个会话
const streamText = ref('')
const streamingConversationId = ref(null)

// 同一时刻只会有一条文字流，但上一轮的 TTS 音频可能还在后台接收。
// 用自增 id 标记当前拥有文字展示状态的请求，避免旧请求收尾时清掉新一轮的内容
let streamRequestSeq = 0
let activeTextRequestId = 0

// 把本轮收到的音频 chunk 合并成一个可播放的 blob URL
function createAudioUrl(chunks, meta) {
  if (!chunks.length) return ''

  // 后端当前下发裸 PCM，需要补 WAV 头；如果后端直接下发 WAV/MP3 也能兼容
  let url
  if (meta.format === 'pcm') {
    url = pcmChunksToWavObjectUrl(chunks, meta.sampleRate || 24000)
  } else if (meta.format === 'wav') {
    url = mergeChunksToObjectUrl(chunks, 'audio/wav')
  } else {
    url = mergeChunksToObjectUrl(chunks)
  }

  audioUrls.add(url)
  return url
}

function stopAudio() {
  audioPlayer.stop()
  playingAudioUrl.value = ''
}

function releaseAudioUrls() {
  for (const url of audioUrls) {
    URL.revokeObjectURL(url)
  }
  audioUrls.clear()
}

function unlockAudio() {
  // 在用户手势里解锁 AudioContext，之后 TTS 返回时才能自动播放
  audioPlayer.unlock().catch((error) => {
    console.warn('音频输出初始化失败：', error)
  })
}

async function playAudio(message) {
  if (!message.audioUrl) return

  playingAudioUrl.value = message.audioUrl
  try {
    await audioPlayer.play(message.audioUrl)
  } catch (error) {
    console.error('音频播放失败：', error)
    playingAudioUrl.value = ''
  }
}

function toggleAudio(message) {
  if (!message.audioUrl) return

  // 再点一次正在播放的消息：停止
  if (playingAudioUrl.value === message.audioUrl && audioPlayer.playing) {
    stopAudio()
    return
  }

  playAudio(message)
}

function toggleAutoRead() {
  autoRead.value = !autoRead.value
  localStorage.setItem('autoRead', autoRead.value ? '1' : '0')
  if (!autoRead.value) stopAudio()
}

let initialMessageHandled = false

// 从知识图谱的“训练这个知识点”进入时，自动选择训练模式并发送首条消息
function applyInitialPrompt() {
  if (initialMessageHandled) return
  initialMessageHandled = true

  if (props.initialTutorMode) {
    tutorMode.value = props.initialTutorMode
  }

  const message = typeof props.initialMessage === 'string' ? props.initialMessage.trim() : ''
  if (!message) {
    emit('initialMessageConsumed')
    return
  }

  inputMessage.value = message
  nextTick(() => {
    resizeInput()
    emit('initialMessageConsumed')
    onSend()
  })
}

onMounted(() => {
  // 页面第一次触摸/点击时就解锁，这样图片上传后自动朗读也能正常出声
  window.addEventListener('pointerdown', unlockAudio, { once: true, passive: true })
  window.addEventListener('click', unlockAudio, { once: true })
  applyInitialPrompt()
})

onBeforeUnmount(() => {
  window.removeEventListener('pointerdown', unlockAudio)
  window.removeEventListener('click', unlockAudio)
  stopAudio()
  releaseAudioUrls()
  audioPlayer.close()
})

// 新建会话时跳过历史加载，切换历史会话时才拉取
let skipNextLoad = false
let historyRequest = 0

// 历史里的 tool 消息只有 event 需要展示，其余工具调用细节不进入界面
function toDisplayMessages(messages) {
  const result = []
  for (const message of messages) {
    if (message.role === 'user' || message.role === 'assistant') {
      result.push(message)
    } else if (message.role === 'tool') {
      const eventMessage = normalizeEventMessage(message.event)
      if (eventMessage) result.push(eventMessage)
    }
  }
  return result
}

async function loadMessage() {
  const conversationId = chat.currentConversationId
  if (!conversationId) {
    chat.messages = []
    return
  }

  const requestId = ++historyRequest
  isLoadingHistory.value = true
  historyError.value = ''

  try {
    const res = await fetchApi(`${baseUrl}/conversations/${conversationId}`, {
      method: 'GET',
      headers: {
        'Authorization': `Bearer ${props.token}`
      },
    })

    if (!res.ok) {
      throw new Error(await readError(res, '加载对话失败'))
    }

    const data = await res.json()
    if (requestId !== historyRequest) return
    if (!Array.isArray(data?.messages)) {
      throw new Error('加载对话失败：服务端返回格式不正确')
    }

    // 历史中包含 system 提示词和工具调用，界面只展示对话消息和事件提示
    chat.messages = toDisplayMessages(data.messages)
    scrollToBottom()
  } catch (error) {
    if (requestId !== historyRequest) return
    console.error(error)
    chat.messages = []
    historyError.value = toErrorMessage(error, '加载对话失败，请重试')
  } finally {
    if (requestId === historyRequest) {
      isLoadingHistory.value = false
    }
  }
}

watch(
  () => chat.currentConversationId,
  (newId, oldId) => {
    if (newId === oldId) return

    if (skipNextLoad) {
      skipNextLoad = false
      return
    }

    stopAudio()
    releaseAudioUrls()
    historyRequest += 1
    isLoadingHistory.value = false
    historyError.value = ''
    attachedImage.value = null
    uploadError.value = ''
    chat.messages = []

    if (newId) {
      loadMessage()
    }
  },
)

const hasUserText = computed(() => chat.messages.some((message) => message.role === 'user'))

// 输入框在「发送中 / 上传图片 / 加载历史」时都不可发送
const isBusy = computed(() => isSending.value || isUploading.value || isLoadingHistory.value)
const canSend = computed(
  () => !isBusy.value && (Boolean(inputMessage.value.trim()) || Boolean(attachedImage.value)),
)
const inputPlaceholder = computed(() => (
  chat.currentConversationId === null
    ? '拍下题目上传，或直接输入问题…'
    : '写下你的想法，按 Enter 发送…'
))

// 只有图片的消息用更紧凑的图片气泡样式
function isMediaOnly(content) {
  return Array.isArray(content)
    && content.length > 0
    && content.every((item) => item.type === 'image_url')
}

// 图片单独发送时用数组，纯文字保持字符串；图文混合时按「图片 + 文字」组织
function buildMessageContent(text, image, imageUrlField) {
  if (!image) return text
  const parts = [{
    type: 'image_url',
    image_url: { url: image[imageUrlField] },
  }]
  if (text) parts.push({ type: 'text', text })
  return parts
}

// 只有回复所属会话仍是当前会话时才展示流式内容，
// 避免用户中途切换会话后旧回复串到新会话里
const streamingText = computed(() => (
  streamingConversationId.value !== null
  && streamingConversationId.value === chat.currentConversationId
    ? streamText.value
    : ''
))

// 已发出请求、但还没收到第一个 token 时，才显示“正在想下一步…”
const isWaitingReply = computed(() => (
  isSending.value
  && streamingConversationId.value === chat.currentConversationId
  && !streamingText.value
))

function updateConversationTitle(conversationId, nextTitle) {
  if (!nextTitle) return

  if (Array.isArray(appConversations.value)) {
    const target = appConversations.value.find((item) => item.id === conversationId)
    if (target) {
      target.title = nextTitle
    } else {
      appConversations.value.unshift({ id: conversationId, title: nextTitle })
    }
  }

  if (chat.currentConversationId === conversationId) {
    chat.title = nextTitle
  }
}

// 对话列表按最近使用时间倒序排列，与后端 order_by(updated_at.desc()) 保持一致。
// 本地新建或继续某个对话时，把它移到最前面，不能追加到末尾。
function promoteConversation(conversationId) {
  if (!Array.isArray(appConversations.value)) return

  const index = appConversations.value.findIndex((item) => item.id === conversationId)
  if (index === -1) {
    appConversations.value.unshift({ id: conversationId, title: null })
    return
  }
  if (index > 0) {
    const [item] = appConversations.value.splice(index, 1)
    appConversations.value.unshift(item)
  }
}

// 调用 /tutor/chat，按 SSE 事件增量更新界面。
// content 可以是纯文本，也可以是 OpenAI 多模态数组（图片 / 图片+文字）
async function requestChat(conversationId, content) {
  const requestId = ++streamRequestSeq
  activeTextRequestId = requestId
  streamingConversationId.value = conversationId
  streamText.value = ''
  isSending.value = true
  const studentId = student.currentStudentId

  // 后端在文本流结束后按块下发 TTS 音频，这里先攒起来
  const audioChunks = []
  const audioMeta = { format: 'mp3', sampleRate: 22050 }
  let assistantMessage = null
  let textCommitted = false

  // 把已收到的文字先落成正式消息，但不结束本轮回复。
  // 事件到达前调用它，保证“文字 -> 事件 -> 后续文字”的显示顺序正确
  function flushStreamText() {
    if (!streamText.value || chat.currentConversationId !== conversationId) return
    assistantMessage = {
      role: 'assistant',
      content: streamText.value,
      audioUrl: '',
    }
    chat.messages.push(assistantMessage)
    streamText.value = ''
  }

  // 文字流结束时立刻把回复落成正式消息并解锁输入框，
  // 音频继续在后台接收，收完再挂到这条消息上
  function commitText() {
    if (textCommitted) return
    textCommitted = true

    flushStreamText()

    // 只有当它仍是最新一条文字流时，才清理共享的流式展示状态
    if (activeTextRequestId === requestId) {
      streamText.value = ''
      streamingConversationId.value = null
      isSending.value = false
    }
  }

  try {
    if (!studentId) {
      throw new Error('请先完善学生信息后再开始对话')
    }

    await streamChat({
      baseUrl,
      token: props.token,
      conversationId,
      studentId,
      content,
      enableTts: autoRead.value,
      onContent(chunk) {
        streamText.value += chunk
      },
      onTitle(nextTitle) {
        updateConversationTitle(conversationId, nextTitle)
      },
      onEvent(event) {
        if (chat.currentConversationId !== conversationId) return
        const eventMessage = normalizeEventMessage(event)
        if (!eventMessage) return
        flushStreamText()
        chat.messages.push(eventMessage)
      },
      onAudioStart(meta) {
        if (meta.format) audioMeta.format = meta.format
        if (meta.sampleRate) audioMeta.sampleRate = meta.sampleRate
        // 后端只有在文字全部输出后才会下发音频，此时即可继续发送下一条
        commitText()
      },
      onAudio(base64) {
        audioChunks.push(base64ToBytes(base64))
      },
    })

    // 没有 TTS 时也要保证文字已经落成正式消息
    commitText()

    // 音频收完后挂到这条消息上，再按需自动朗读
    if (assistantMessage && chat.currentConversationId === conversationId && audioChunks.length) {
      assistantMessage.audioUrl = createAudioUrl(audioChunks, audioMeta)
      if (autoRead.value && assistantMessage.audioUrl) {
        playAudio(assistantMessage)
      }
    }
  } catch (error) {
    const wasCommitted = textCommitted
    // 流中断时保留已收到的部分内容，避免已显示的内容突然消失
    commitText()

    // 文字已经完整输出，只是后续音频失败：不再提示“消息没发出去”
    if (wasCommitted) {
      console.warn('回复音频生成失败：', error)
      return
    }
    throw error
  } finally {
    if (activeTextRequestId === requestId && !textCommitted) {
      streamText.value = ''
      streamingConversationId.value = null
      isSending.value = false
    }
  }
}

function scrollToBottom() {
  nextTick(() => {
    if (chatBody.value) {
      chatBody.value.scrollTop = chatBody.value.scrollHeight
    }
  })
}

watch(
  () => [chat.messages.length, isSending.value, streamingText.value],
  () => scrollToBottom(),
)

function resizeInput() {
  const el = inputEl.value
  if (!el) return
  el.style.height = 'auto'
  el.style.height = `${Math.min(el.scrollHeight, 150)}px`
}

watch(inputMessage, () => nextTick(resizeInput))

async function upload(file) {
  const formData = new FormData()
  formData.append('file', file)

  const res = await fetchApi(`${baseUrl}/upload`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${props.token}`
    },
    body: formData
  })

  if (!res.ok) {
    throw new Error(await readError(res, '上传失败'))
  }

  const data = await res.json()
  if (!data || !data.key || !data.url) {
    throw new Error('上传失败：服务端未返回图片地址')
  }
  return data
}

// 选择图片后先上传并显示在输入框上方，等用户点击发送再真正发起对话
async function attachImage(loadImage) {
  if (isBusy.value) return

  uploadError.value = ''
  sendError.value = ''
  isUploading.value = true
  try {
    const img = await loadImage()
    attachedImage.value = { key: img.key, url: img.url }
  } catch (error) {
    console.error(error)
    uploadError.value = toErrorMessage(error, '上传图片失败，请重试')
  } finally {
    isUploading.value = false
  }
}

async function onFileSelect(event) {
  const file = event.target.files[0]
  if (!file) return
  event.target.value = ''

  await attachImage(async () => {
    // 先压缩再上传，避免大图走 frp 时超过网关超时
    const uploadFile = await compressImage(file)
    return upload(uploadFile)
  })
}

async function startConversation() {
  const res = await fetchApi(`${baseUrl}/tutor/start`, {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${props.token}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      tutor_mode: tutorMode.value,
      student_id: student.currentStudentId,
    }),
  })

  if (!res.ok) {
    throw new Error(await readError(res, '创建对话失败'))
  }

  const data = await res.json()
  if (!data?.id) {
    throw new Error('创建对话失败：服务端未返回会话编号')
  }
  return data.id
}

async function onSend(presetText) {
  if (isBusy.value) return

  const isPresetText = typeof presetText === 'string'
  const userText = isPresetText ? presetText.trim() : inputMessage.value.trim()
  const image = isPresetText ? null : attachedImage.value
  if (!userText && !image) return
  if (!student.currentStudentId) {
    sendError.value = '请先完善学生信息后再发送消息'
    return
  }

  // 发送本身是用户手势，先解锁音频，保证本轮回复能自动朗读
  unlockAudio()

  sendError.value = ''
  uploadError.value = ''

  const isNewConversation = chat.currentConversationId === null
  let conversationId = chat.currentConversationId
  let requestStarted = false

  // 立即清空输入区，失败时再恢复，操作手感与常见 AI 对话一致
  if (!isPresetText) {
    inputMessage.value = ''
    attachedImage.value = null
    nextTick(() => {
      resizeInput()
    })
  }

  isSending.value = true
  try {
    if (isNewConversation) {
      conversationId = await startConversation()
      // 新建会话后不要按 conversationId 去拉历史，直接展示本轮消息
      skipNextLoad = true
      historyError.value = ''
      chat.currentConversationId = conversationId
    }

    promoteConversation(conversationId)

    // 本地展示用可访问的图片 url，发给后端时用图片 key
    chat.messages.push({
      role: 'user',
      content: buildMessageContent(userText, image, 'url'),
    })

    requestStarted = true
    await requestChat(
      conversationId,
      buildMessageContent(userText, image, 'key'),
    )
  } catch (error) {
    console.error(error)
    const message = toErrorMessage(
      error,
      isNewConversation ? '创建对话失败，请重试' : '发送失败，请稍后重试',
    )
    if (isNewConversation && !conversationId && !isPresetText) {
      // 会话还没建起来：把文字和图片还给用户，方便直接重试
      if (!inputMessage.value) inputMessage.value = userText
      if (!attachedImage.value) attachedImage.value = image
      nextTick(() => {
        resizeInput()
      })
    }
    sendError.value = message
    // requestChat 内部会自己重置 isSending；
    // 只有请求还没真正开始时，才需要在这里恢复
    if (!requestStarted) {
      isSending.value = false
    }
  }
}

function onQuizSubmit({ id, answer }) {
  if (isBusy.value || !answer) return
  onSend(buildQuizAnswerMessage(id, answer))
}

function onEnter(event) {
  // 中文输入法组词时的回车用于确认候选词，不触发发送
  if (event.isComposing || event.keyCode === 229) return
  event.preventDefault()
  onSend()
}
</script>

<template>
  <div class="chat">
    <template v-if="chat.currentConversationId !== null">
      <div ref="chatBody" class="chat-body" aria-live="polite">
        <div v-if="isLoadingHistory" class="history-loading">
          <span class="spinner" aria-hidden="true"></span>
          正在加载对话…
        </div>
        <div v-else-if="historyError" class="history-load-error">
          <ErrorNotice title="没能加载这段对话" :message="historyError" :dismissible="false" />
          <button class="retry-btn history-retry" type="button" @click="loadMessage">再试一次</button>
        </div>
        <template v-for="(msg, index) in chat.messages" :key="index">
          <div v-if="msg.role === 'quiz'" class="message left">
            <div class="avatar" aria-hidden="true">问</div>
            <QuizCard :quiz="msg.quiz" :disabled="isBusy" @submit="onQuizSubmit" />
          </div>
          <div v-else-if="msg.role === 'event'" class="event-notice" role="status">
            <span class="event-dot" aria-hidden="true"></span>
            <span>{{ msg.content }}</span>
          </div>
          <div v-else :class="msg.role === 'user' ? 'message right' : 'message left'">
            <div class="avatar" aria-hidden="true">
              {{ msg.role === 'user' ? '我' : '问' }}
            </div>
            <div class="bubble"
              :class="{ 'has-image': Array.isArray(msg.content), 'media-only': isMediaOnly(msg.content) }">
              <div v-if="typeof msg.content === 'string'" class="markdown-body" v-html="renderMarkdown(msg.content)">
              </div>
              <template v-else-if="Array.isArray(msg.content)">
                <template v-for="(item, itemIndex) in msg.content" :key="itemIndex">
                  <img v-if="item.type === 'image_url'" :src="item.image_url.url" alt="上传的题目图片" class="image" />
                  <div v-else-if="item.type === 'text'" class="markdown-body"
                    v-html="renderMarkdown(item.text || '')"></div>
                </template>
              </template>
              <button
                v-if="msg.audioUrl"
                class="audio-toggle"
                :class="{ playing: playingAudioUrl === msg.audioUrl }"
                type="button"
                :aria-label="playingAudioUrl === msg.audioUrl ? '暂停朗读' : '朗读这条回复'"
                @click="toggleAudio(msg)"
              >
                <svg v-if="playingAudioUrl === msg.audioUrl" viewBox="0 0 24 24" fill="none" stroke="currentColor"
                  stroke-width="2" stroke-linecap="round" aria-hidden="true">
                  <path d="M9 5v14M15 5v14" />
                </svg>
                <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"
                  stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
                  <path d="M11 5 6 9H3v6h3l5 4V5Z" />
                  <path d="M15.5 8.5a5 5 0 0 1 0 7" />
                </svg>
                <span>{{ playingAudioUrl === msg.audioUrl ? '暂停' : '朗读' }}</span>
              </button>
            </div>
          </div>
        </template>

        <!-- 流式回复：边接收边渲染 -->
        <div v-if="streamingText" class="message left">
          <div class="avatar" aria-hidden="true">问</div>
          <div class="bubble">
            <div class="markdown-body" v-html="renderMarkdown(streamingText)"></div>
          </div>
        </div>

        <div v-if="isWaitingReply" class="message left" role="status" aria-label="正在回复">
          <div class="avatar" aria-hidden="true">问</div>
          <div class="bubble typing-bubble">
            <span class="typing-dots" aria-hidden="true"><i></i><i></i><i></i></span>
            <span class="typing-label">正在想下一步…</span>
          </div>
        </div>
      </div>

    </template>

    <div v-else class="chat-welcome">
      <h1 class="welcome-title">拍下题目，或者直接问我</h1>
      <p class="welcome-subtitle">可以拍照上传题目，也可以只输入文字。</p>

      <div class="mode-picker">
        <span class="mode-picker-label">教学方式</span>
        <div class="mode-switch" role="radiogroup" aria-label="选择教学方式">
          <button v-for="mode in tutorModes" :key="mode.value" class="mode-option"
            :class="{ active: tutorMode === mode.value }" type="button" role="radio"
            :aria-checked="tutorMode === mode.value" :tabindex="tutorMode === mode.value ? 0 : -1"
            :disabled="isSending" @click="tutorMode = mode.value" @keydown="onModeKeydown">
            {{ mode.label }}
          </button>
        </div>
        <p class="mode-hint">{{ activeMode.hint }}</p>
      </div>

      <div class="welcome-guide">
        <ol class="guide-list">
          <li v-for="(step, index) in guideSteps" :key="step" class="guide-item">
            <span class="guide-num">{{ index + 1 }}</span>
            <span class="guide-copy">{{ step }}</span>
          </li>
        </ol>
      </div>
    </div>

    <div class="chat-composer">
      <div v-if="chat.currentConversationId !== null && showNextStepHint && !hasUserText && !isSending && !isLoadingHistory && !historyError"
        class="next-step-hint">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
          stroke-linejoin="round" aria-hidden="true">
          <path d="M9 18l6-6-6-6"></path>
        </svg>
        <span><strong>轮到你了</strong>：在下方写下你的想法，按 Enter 发送。</span>
        <button class="next-step-close" type="button" aria-label="关闭提示" @click="showNextStepHint = false">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
            aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18"></path>
          </svg>
        </button>
      </div>

      <div v-if="sendError" class="composer-error">
        <ErrorNotice title="消息没发出去" :message="sendError" @dismiss="sendError = ''" />
      </div>

      <div v-if="uploadError" class="composer-error">
        <ErrorNotice title="图片上传失败" :message="uploadError" @dismiss="uploadError = ''" />
      </div>

      <p v-if="isUploading" class="upload-status">
        <span class="spinner" aria-hidden="true"></span>
        正在上传图片，请稍等…
      </p>

      <div v-if="attachedImage" class="attachment-preview">
        <img :src="attachedImage.url" alt="已选择的题目图片" class="attachment-image" />
        <button class="attachment-remove" type="button" aria-label="移除图片" :disabled="isSending"
          @click="attachedImage = null">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </div>

      <div class="chat-footer">
        <button
          class="auto-read-toggle"
          :class="{ active: autoRead }"
          type="button"
          :aria-pressed="autoRead"
          :aria-label="autoRead ? '关闭自动朗读' : '开启自动朗读'"
          :title="autoRead ? '自动朗读已开启' : '自动朗读已关闭'"
          @click="toggleAutoRead"
        >
          <svg v-if="autoRead" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
            stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M11 5 6 9H3v6h3l5 4V5Z" />
            <path d="M15.5 8.5a5 5 0 0 1 0 7" />
          </svg>
          <svg v-else viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"
            stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
            <path d="M11 5 6 9H3v6h3l5 4V5Z" />
            <path d="m16 9 5 6M21 9l-5 6" />
          </svg>
        </button>
        <label class="attach-btn" :class="{ busy: isSending || isUploading }" title="上传或拍摄图片"
          aria-label="上传或拍摄图片">
          <input type="file" accept="image/*" :disabled="isSending || isUploading || isLoadingHistory"
            @change="onFileSelect">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
            stroke-linejoin="round" aria-hidden="true">
            <rect x="3" y="3" width="18" height="18" rx="3" ry="3"></rect>
            <circle cx="8.5" cy="8.5" r="1.5"></circle>
            <path d="m21 15-4.5-4.5L7 20"></path>
          </svg>
        </label>
        <textarea ref="inputEl" class="chat-input" rows="1" :placeholder="inputPlaceholder" v-model="inputMessage"
          aria-label="输入消息" :disabled="isLoadingHistory" @input="resizeInput"
          @keydown.enter.exact="onEnter"></textarea>
        <button class="chat-send" type="button" aria-label="发送消息"
          :disabled="!canSend" @click="onSend()">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2"
            stroke-linecap="round" stroke-linejoin="round">
            <path d="M12 19V5" />
            <path d="M5 12l7-7 7 7" />
          </svg>
        </button>
      </div>
    </div>
  </div>
</template>
