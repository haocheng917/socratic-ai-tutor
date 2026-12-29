<!--
  账号记录页
  - kind="credits"：积分明细，GET /credits/transactions（分页）
  - kind="orders"：订单记录，GET /orders/
  - 点击「返回」会向父组件派发 close 事件
-->

<script setup>
import { computed, onMounted, ref } from 'vue'
import ErrorNotice from './ErrorNotice.vue'
import { fetchApi, readError, toErrorMessage } from '../utils/http.js'

const props = defineProps({
  token: { type: String, default: '' },
  kind: { type: String, default: 'credits' },
})
defineEmits(['close'])

const baseUrl = import.meta.env.VITE_API_BASE_URL || '/api'

const items = ref([])
const isLoading = ref(true)
const loadError = ref('')
const page = ref(1)
const hasMore = ref(false)
const isLoadingMore = ref(false)

const isCredits = computed(() => props.kind !== 'orders')
const title = computed(() => (isCredits.value ? '积分明细' : '订单记录'))
const subtitle = computed(() => (
  isCredits.value ? '记录每一次积分获取与消耗' : '查看会员套餐与积分充值的订单状态'
))

const PLAN_LABELS = {
  free: '免费用户',
  plus: '进阶版',
  pro: '尊享版',
}

const CREDIT_TYPE_LABELS = {
  register: '注册赠送',
  purchase: '购买积分',
  consume: '对话消耗',
  membership_reward: '会员每日积分',
  membership_upgrade: '会员升级补发',
}

const ORDER_STATUS_LABELS = {
  pending: '待支付',
  paid: '已支付',
  completed: '已完成',
  cancelled: '已取消',
  refunded: '已退款',
}

function formatPrice(value) {
  const cents = Number(value)
  if (!Number.isFinite(cents)) return '--'
  const yuan = cents / 100
  if (Number.isInteger(yuan)) return String(yuan)
  return yuan.toFixed(2).replace(/0+$/, '').replace(/\.$/, '')
}

function formatCredits(value) {
  const credits = Number(value)
  if (!Number.isFinite(credits)) return '--'
  return String(credits).replace(/\B(?=(\d{3})+(?!\d))/g, ',')
}

function formatDateTime(value) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''

  const pad = (part) => String(part).padStart(2, '0')
  return `${date.getFullYear()}.${pad(date.getMonth() + 1)}.${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function creditTypeLabel(item) {
  const key = String(item?.type || '').toLowerCase()
  return CREDIT_TYPE_LABELS[key] || '积分变动'
}

function getCreditDelta(item) {
  const amount = Number(item?.amount) || 0
  const key = String(item?.type || '').toLowerCase()
  return key === 'consume' && amount > 0 ? -amount : amount
}

function formatSignedCredits(value) {
  const amount = Number(value) || 0
  return `${amount > 0 ? '+' : ''}${formatCredits(amount)}`
}

function orderTitle(item) {
  if (item?.plan_code) {
    return PLAN_LABELS[item.plan_code] || item.plan_code
  }
  const credits = Number(item?.credits)
  if (Number.isFinite(credits) && credits > 0) {
    return `${formatCredits(credits)} 积分`
  }
  return '订单'
}

function orderStatusLabel(item) {
  const key = String(item?.status || '').toLowerCase()
  return ORDER_STATUS_LABELS[key] || item?.status || '未知状态'
}

async function loadItems({ append = false } = {}) {
  if (!props.token) {
    isLoading.value = false
    return
  }

  if (append && isLoadingMore.value) return

  if (append) {
    isLoadingMore.value = true
  } else {
    isLoading.value = true
    loadError.value = ''
  }

  try {
    if (isCredits.value) {
      const currentPage = append ? page.value + 1 : 1
      const res = await fetchApi(`${baseUrl}/credits/transactions?page=${currentPage}&page_size=20`, {
        headers: {
          Accept: 'application/json',
          Authorization: `Bearer ${props.token}`,
        },
      })
      if (!res.ok) {
        throw new Error(await readError(res, '加载积分明细失败'))
      }
      const data = await res.json()
      const list = Array.isArray(data) ? data : Array.isArray(data?.transactions) ? data.transactions : []
      items.value = append ? [...items.value, ...list] : list
      page.value = currentPage
      hasMore.value = Boolean(
        data?.has_more ?? (Number(data?.total) > currentPage * 20),
      )
    } else {
      const res = await fetchApi(`${baseUrl}/orders/`, {
        headers: {
          Accept: 'application/json',
          Authorization: `Bearer ${props.token}`,
        },
      })
      if (!res.ok) {
        throw new Error(await readError(res, '加载订单记录失败'))
      }
      const data = await res.json()
      items.value = Array.isArray(data) ? data : Array.isArray(data?.orders) ? data.orders : []
      hasMore.value = false
    }
    loadError.value = ''
  } catch (error) {
    console.error(error)
    if (!append) {
      items.value = []
    }
    loadError.value = toErrorMessage(error, isCredits.value ? '加载积分明细失败' : '加载订单记录失败')
  } finally {
    isLoading.value = false
    isLoadingMore.value = false
  }
}

onMounted(loadItems)
</script>

<template>
  <div class="records-page">
    <header class="records-nav">
      <button class="records-back" type="button" aria-label="返回" @click="$emit('close')">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
          stroke-linejoin="round" aria-hidden="true">
          <path d="m15 18-6-6 6-6" />
        </svg>
        <span>返回</span>
      </button>

      <a class="records-brand" href="/" aria-label="启问首页">
        <span class="records-brand-mark" aria-hidden="true">
          <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round"
            stroke-linejoin="round">
            <path
              d="M21 11.5a8.4 8.4 0 0 1-8.5 8.3 9.8 9.8 0 0 1-3.2-.6L4 21l1.7-4.5A8 8 0 0 1 4 11.5 8.4 8.4 0 0 1 12.5 3 8.4 8.4 0 0 1 21 11.5Z" />
            <path d="M9 10.5h6M9 13.5h3.5" />
          </svg>
        </span>
        <span>启问</span>
      </a>

      <span class="records-nav-divider" aria-hidden="true"></span>
      <span class="records-nav-label">{{ title }}</span>
    </header>

    <main class="records-main">
      <header class="records-heading">
        <h1 class="records-title">{{ title }}</h1>
        <p class="records-desc">{{ subtitle }}</p>
      </header>

      <div class="credit-ledger" :aria-busy="isLoading">
        <template v-if="isLoading">
          <div v-for="n in 4" :key="`skeleton-${n}`" class="credit-record credit-record--skeleton" aria-hidden="true">
            <div class="credit-record-main">
              <span class="skeleton-line skeleton-line--title"></span>
              <span class="skeleton-line skeleton-line--desc"></span>
            </div>
            <span class="skeleton-line skeleton-line--price"></span>
          </div>
        </template>

        <div v-else-if="loadError && !items.length" class="records-state">
          <ErrorNotice :title="isCredits ? '没能加载积分明细' : '没能加载订单记录'" :message="loadError"
            :dismissible="false" />
          <button class="records-retry" type="button" @click="loadItems()">再试一次</button>
        </div>

        <div v-else-if="!items.length" class="records-empty">
          {{ isCredits ? '暂无积分记录' : '暂无订单记录' }}
        </div>

        <template v-else>
          <template v-if="isCredits">
            <article v-for="item in items" :key="item.id" class="credit-record">
              <div class="credit-record-main">
                <strong class="credit-record-title">{{ creditTypeLabel(item) }}</strong>
                <span v-if="item.description" class="credit-record-desc">{{ item.description }}</span>
              </div>
              <div class="credit-record-side">
                <strong class="credit-record-amount" :class="{ 'is-minus': getCreditDelta(item) < 0 }">
                  {{ formatSignedCredits(getCreditDelta(item)) }}
                </strong>
                <time class="credit-record-time" :datetime="item.created_at">
                  {{ formatDateTime(item.created_at) }}
                </time>
              </div>
            </article>

            <div v-if="loadError" class="records-more">
              <span class="records-error">{{ loadError }}</span>
              <button class="records-retry" type="button" @click="loadItems({ append: true })">
                重试
              </button>
            </div>
            <div v-else-if="hasMore" class="records-more">
              <button class="records-retry" type="button" :disabled="isLoadingMore" @click="loadItems({ append: true })">
                {{ isLoadingMore ? '加载中…' : '加载更多' }}
              </button>
            </div>
          </template>

          <template v-else>
            <article v-for="item in items" :key="item.id" class="credit-record">
              <div class="credit-record-main">
                <strong class="credit-record-title">{{ orderTitle(item) }}</strong>
                <span class="credit-record-desc">订单 #{{ item.id }}</span>
              </div>
              <div class="credit-record-side">
                <strong class="credit-record-amount">¥{{ formatPrice(item.amount) }}</strong>
                <span class="order-record-meta">
                  <span class="order-record-status" :class="`is-${String(item.status || '').toLowerCase()}`">
                    {{ orderStatusLabel(item) }}
                  </span>
                  <time class="credit-record-time" :datetime="item.created_at">
                    {{ formatDateTime(item.created_at) }}
                  </time>
                </span>
              </div>
            </article>
          </template>
        </template>
      </div>
    </main>
  </div>
</template>

<style scoped>
.records-page {
  --membership-ink: #1f2421;
  --membership-ink-soft: #3a403c;
  --membership-muted: #6a706b;
  --membership-muted-soft: #8d938e;
  --membership-line: #e5e7e3;
  --membership-line-strong: #d4d7d1;
  --membership-accent: #2f6b57;
  --membership-accent-strong: #245444;
  --membership-accent-soft: #edf3f0;
  --membership-paper: #ffffff;

  height: 100dvh;
  min-height: 100dvh;
  width: 100%;
  overflow-x: hidden;
  overflow-y: auto;
  color: var(--membership-ink);
  color-scheme: light;
  font-family: "Inter", "HarmonyOS Sans SC", "PingFang SC", "Microsoft YaHei", "Noto Sans SC", system-ui,
    -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
  text-rendering: optimizeLegibility;
  background:
    radial-gradient(920px 420px at 50% -180px, #e8f1eb 0%, rgba(232, 241, 235, 0) 72%),
    var(--membership-paper);
}

.records-page *,
.records-page *::before,
.records-page *::after {
  box-sizing: border-box;
}

.records-nav {
  position: sticky;
  top: 0;
  z-index: 20;
  display: flex;
  align-items: center;
  gap: 12px;
  height: 56px;
  padding: 0 clamp(16px, 4vw, 40px);
  border-bottom: 1px solid rgba(229, 231, 227, 0.85);
  background: rgba(255, 255, 255, 0.82);
  backdrop-filter: blur(14px);
  -webkit-backdrop-filter: blur(14px);
}

.records-brand {
  display: inline-flex;
  align-items: center;
  gap: 9px;
  color: var(--membership-ink);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.01em;
  text-decoration: none;
}

.records-brand-mark {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  border: 1px solid #d3e4da;
  border-radius: 8px;
  background: var(--membership-accent-soft);
  color: var(--membership-accent-strong);
}

.records-brand-mark svg {
  width: 18px;
  height: 18px;
}

.records-nav-divider {
  width: 1px;
  height: 16px;
  background: var(--membership-line-strong);
}

.records-nav-label {
  margin-right: auto;
  color: var(--membership-muted);
  font-size: 12.5px;
  font-weight: 500;
  letter-spacing: 0.02em;
}

.records-back {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  flex: none;
  height: 34px;
  padding: 0 12px 0 9px;
  border: 1px solid var(--membership-line);
  border-radius: 9px;
  background: #fff;
  color: var(--membership-ink-soft);
  font: inherit;
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.records-back svg {
  width: 16px;
  height: 16px;
}

.records-back:hover {
  border-color: var(--membership-accent);
  background: var(--membership-accent-soft);
  color: var(--membership-accent-strong);
}

.records-main {
  width: min(100%, 1080px);
  margin: 0 auto;
  padding: clamp(20px, 3.6vw, 32px) clamp(20px, 4vw, 32px) 40px;
}

.records-heading {
  max-width: 760px;
  margin: 0 auto clamp(16px, 2.4vw, 24px);
  text-align: center;
}

.records-title {
  margin: 0 0 6px;
  color: var(--membership-ink);
  font-size: clamp(22px, 2.4vw, 28px);
  font-weight: 650;
  letter-spacing: -0.02em;
}

.records-desc {
  margin: 0;
  color: var(--membership-muted);
  font-size: 12.5px;
  line-height: 1.6;
}

.credit-ledger {
  max-width: 760px;
  margin: 0 auto;
  overflow: hidden;
  border: 1px solid var(--membership-line);
  border-radius: 14px;
  background: #fff;
  box-shadow: 0 1px 2px rgba(35, 40, 36, 0.04);
}

.credit-record {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 14px 16px;
  background: #fff;
}

.credit-record + .credit-record {
  border-top: 1px solid var(--membership-line);
}

.credit-record-main {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.credit-record-title {
  color: var(--membership-ink);
  font-size: 13.5px;
  font-weight: 600;
  line-height: 1.4;
}

.credit-record-desc {
  color: var(--membership-muted);
  font-size: 11.5px;
  line-height: 1.45;
  overflow-wrap: anywhere;
}

.credit-record-side {
  display: flex;
  flex-direction: column;
  align-items: flex-end;
  flex: none;
  gap: 3px;
}

.credit-record-amount {
  color: var(--membership-accent-strong);
  font-size: 15px;
  font-weight: 700;
  line-height: 1.3;
  white-space: nowrap;
}

.credit-record-amount.is-minus {
  color: #b4453b;
}

.credit-record-time {
  color: var(--membership-muted-soft);
  font-size: 11px;
  line-height: 1.4;
  white-space: nowrap;
}

.order-record-meta {
  display: inline-flex;
  align-items: center;
  justify-content: flex-end;
  gap: 6px;
  flex-wrap: wrap;
}

.order-record-status {
  display: inline-flex;
  align-items: center;
  height: 18px;
  padding: 0 7px;
  border-radius: 999px;
  background: #f1f2ef;
  color: var(--membership-muted);
  font-size: 10.5px;
  font-weight: 600;
  line-height: 1;
  white-space: nowrap;
}

.order-record-status.is-paid,
.order-record-status.is-completed {
  background: var(--membership-accent-soft);
  color: var(--membership-accent-strong);
}

.order-record-status.is-pending {
  background: #fdf8ea;
  color: #7a5f1e;
}

.order-record-status.is-cancelled,
.order-record-status.is-refunded {
  background: #fdf5f3;
  color: #b4453b;
}

.credit-record--skeleton {
  pointer-events: none;
}

.credit-record--skeleton .skeleton-line--title {
  width: 42%;
  height: 14px;
}

.credit-record--skeleton .skeleton-line--desc {
  width: 64%;
}

.credit-record--skeleton .skeleton-line--price {
  flex: none;
  width: 72px;
  height: 18px;
  margin: 0;
}

.skeleton-line {
  display: block;
  height: 12px;
  border-radius: 6px;
  background: linear-gradient(90deg, #f1f3ef 25%, #e7eae4 37%, #f1f3ef 63%);
  background-size: 400% 100%;
  animation: records-skeleton 1.4s ease infinite;
}

.skeleton-line--title {
  width: 42%;
  height: 18px;
}

.skeleton-line--desc {
  width: 64%;
}

.skeleton-line--price {
  width: 36%;
  height: 34px;
  margin: 6px 0 4px;
}

.records-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  padding: 24px;
}

.records-state .error-notice {
  width: min(100%, 520px);
}

.records-empty {
  padding: 28px 16px;
  color: var(--membership-muted);
  font-size: 12.5px;
  line-height: 1.6;
  text-align: center;
}

.records-more {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid var(--membership-line);
  background: #fbfcfa;
}

.records-error {
  color: #8c342c;
  font-size: 11.5px;
  line-height: 1.5;
  text-align: center;
}

.records-retry {
  height: 38px;
  padding: 0 18px;
  border: 1px solid var(--membership-line-strong);
  border-radius: 9px;
  background: #fff;
  color: var(--membership-ink-soft);
  font: inherit;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  transition: border-color 0.15s ease, color 0.15s ease, background 0.15s ease;
}

.records-retry:hover:not(:disabled) {
  border-color: var(--membership-accent);
  background: var(--membership-accent-soft);
  color: var(--membership-accent-strong);
}

.records-retry:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

@keyframes records-skeleton {
  from {
    background-position: 100% 50%;
  }

  to {
    background-position: 0 50%;
  }
}

@media (max-width: 560px) {
  .credit-record {
    gap: 10px;
    padding: 12px;
  }

  .order-record-meta {
    flex-direction: column;
    align-items: flex-end;
    gap: 3px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .skeleton-line {
    animation: none;
  }
}
</style>
