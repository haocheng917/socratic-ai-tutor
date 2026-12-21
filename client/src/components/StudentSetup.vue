<!--
  学生信息登记 / 切换
  - 首次登录且没有学生信息时作为不可关闭的引导弹窗，必须先登记才能使用导师功能
  - 之后可以从侧栏打开，用来切换当前学生或添加新的学生
-->

<script setup>
import { computed, ref } from 'vue'
import { useStudentStore } from '../stores/student'
import { GRADES, gradeLabel } from '../utils/students'
import { toErrorMessage } from '../utils/http'
import ErrorNotice from './ErrorNotice.vue'

const props = defineProps({
  token: { type: String, required: true },
  closable: { type: Boolean, default: true },
})
const emit = defineEmits(['close', 'changed'])

const student = useStudentStore()

const name = ref('')
const grade = ref(null)
const region = ref('')
const errorMessage = ref('')
const isSaving = ref(false)

const hasStudents = computed(() => student.hasStudents)

function choose(item) {
  if (item.id === student.currentStudentId) {
    if (props.closable) emit('close')
    return
  }
  student.selectStudent(item.id)
  emit('changed', item.id)
}

function close() {
  if (!props.closable || isSaving.value) return
  emit('close')
}

function validate() {
  if (!grade.value) {
    errorMessage.value = '请选择学生所在年级'
    return false
  }
  if (!region.value.trim()) {
    errorMessage.value = '请填写学生所在地区'
    return false
  }
  return true
}

async function save() {
  if (isSaving.value || !validate()) return

  errorMessage.value = ''
  isSaving.value = true
  try {
    const id = await student.create(props.token, {
      name: name.value,
      grade: grade.value,
      region: region.value,
    })
    name.value = ''
    grade.value = null
    region.value = ''
    emit('changed', id)
  } catch (error) {
    errorMessage.value = toErrorMessage(error, '保存学生信息失败')
  } finally {
    isSaving.value = false
  }
}
</script>

<template>
  <Teleport to="body">
    <div class="student-overlay" role="dialog" aria-modal="true" aria-labelledby="student-setup-title">
      <div class="student-card">
        <header class="student-head">
          <span class="student-icon" aria-hidden="true">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"
              stroke-linejoin="round">
              <circle cx="12" cy="8" r="3.6" />
              <path d="M5 20a7 7 0 0 1 14 0" />
            </svg>
          </span>
          <div class="student-head-copy">
            <h2 id="student-setup-title" class="student-title">
              {{ hasStudents ? '学生信息' : '先登记学生信息' }}
            </h2>
            <p class="student-subtitle">
              {{ hasStudents
                ? '切换当前学生，或添加新的学生。'
                : '填写学生所在年级和地区，导师会按对应学段来讲解。登记后才能开始对话。' }}
            </p>
          </div>
          <button v-if="closable" class="student-close" type="button" aria-label="关闭" @click="close">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"
              stroke-linejoin="round" aria-hidden="true">
              <path d="M6 6l12 12M18 6L6 18" />
            </svg>
          </button>
        </header>

        <div v-if="hasStudents" class="student-existing">
          <span class="student-section-label">当前学生</span>
          <div class="student-list">
            <button v-for="item in student.students" :key="item.id" class="student-option"
              :class="{ active: item.id === student.currentStudentId }" type="button"
              @click="choose(item)">
              <span class="student-option-main">
                <strong class="student-option-name">{{ item.name || '未命名学生' }}</strong>
                <span class="student-option-meta">{{ gradeLabel(item.grade) }} · {{ item.region }}</span>
              </span>
              <span v-if="item.id === student.currentStudentId" class="student-option-badge">当前</span>
            </button>
          </div>
        </div>

        <form class="student-form" @submit.prevent="save">
          <span v-if="hasStudents" class="student-section-label">添加学生</span>

          <ErrorNotice v-if="errorMessage" title="" :message="errorMessage" @dismiss="errorMessage = ''" />

          <div class="student-field">
            <label class="student-field-label" for="student-name">姓名或昵称（选填）</label>
            <input id="student-name" v-model="name" class="student-input" type="text" name="studentName"
              maxlength="20" placeholder="例如：小明" autocomplete="off" />
          </div>

          <div class="student-field">
            <span class="student-field-label">年级</span>
            <div class="student-grade-grid" role="radiogroup" aria-label="选择年级">
              <button v-for="item in GRADES" :key="item.value" class="student-grade" type="button" role="radio"
                :class="{ active: grade === item.value }" :aria-checked="grade === item.value"
                :disabled="isSaving" @click="grade = item.value">
                {{ item.label }}
              </button>
            </div>
          </div>

          <div class="student-field">
            <label class="student-field-label" for="student-region">所在地区</label>
            <input id="student-region" v-model="region" class="student-input" type="text" name="studentRegion"
              maxlength="50" placeholder="例如：北京市" autocomplete="off" required />
          </div>

          <div class="student-actions">
            <button v-if="closable" class="student-cancel" type="button" :disabled="isSaving" @click="close">
              取消
            </button>
            <button class="student-submit" type="submit" :disabled="isSaving">
              {{ isSaving ? '保存中…' : '保存' }}
            </button>
          </div>
        </form>
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.student-overlay {
  position: fixed;
  inset: 0;
  z-index: 110;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 20px;
  background: rgba(18, 32, 31, 0.45);
  backdrop-filter: blur(3px);
  animation: student-fade 0.2s ease both;
}

.student-card {
  width: min(100%, 460px);
  max-height: calc(100dvh - 40px);
  overflow-y: auto;
  padding: 28px;
  border: 1px solid #e5e7e3;
  border-radius: 18px;
  background: #fff;
  box-shadow: 0 24px 60px -28px rgba(18, 32, 31, 0.45);
  color: #1f2421;
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans SC", system-ui, -apple-system, sans-serif;
  animation: student-rise 0.24s cubic-bezier(0.22, 0.8, 0.3, 1) both;
}

.student-head {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  margin-bottom: 20px;
}

.student-icon {
  display: grid;
  place-items: center;
  flex: none;
  width: 42px;
  height: 42px;
  border-radius: 12px;
  background: #eef6f1;
  color: #2f6b57;
}

.student-icon svg {
  width: 23px;
  height: 23px;
}

.student-head-copy {
  flex: 1;
  min-width: 0;
}

.student-title {
  margin: 0;
  font-size: 21px;
  font-weight: 700;
  letter-spacing: -0.02em;
}

.student-subtitle {
  margin: 6px 0 0;
  color: #6a706b;
  font-size: 13px;
  line-height: 1.6;
}

.student-close {
  display: grid;
  place-items: center;
  flex: none;
  width: 32px;
  height: 32px;
  padding: 0;
  border: 0;
  border-radius: 9px;
  background: transparent;
  color: #6a706b;
  cursor: pointer;
  transition: background 0.16s ease, color 0.16s ease;
}

.student-close svg {
  width: 18px;
  height: 18px;
}

.student-close:hover {
  background: #f2f5f3;
  color: #1f2421;
}

.student-existing {
  margin-bottom: 18px;
}

.student-section-label {
  display: block;
  margin-bottom: 8px;
  color: #33433f;
  font-size: 12.5px;
  font-weight: 600;
}

.student-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.student-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  width: 100%;
  padding: 10px 12px;
  border: 1px solid #e5e7e3;
  border-radius: 11px;
  background: #fff;
  color: #1f2421;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease;
}

.student-option:hover {
  border-color: #cfdad7;
  background: #f7f9f8;
}

.student-option.active {
  border-color: #2f6b57;
  background: #f0f7f3;
}

.student-option-main {
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}

.student-option-name {
  font-size: 14px;
  font-weight: 600;
}

.student-option-meta {
  color: #6a706b;
  font-size: 12px;
}

.student-option-badge {
  flex: none;
  padding: 2px 8px;
  border-radius: 999px;
  background: #2f6b57;
  color: #fff;
  font-size: 11px;
  font-weight: 600;
}

.student-form {
  display: flex;
  flex-direction: column;
}

.student-form :deep(.error-notice) {
  margin-bottom: 14px;
}

.student-field {
  display: flex;
  flex-direction: column;
  gap: 7px;
  margin-bottom: 16px;
}

.student-field-label {
  color: #33433f;
  font-size: 12.5px;
  font-weight: 600;
}

.student-input {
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

.student-input::placeholder {
  color: #a9b5b2;
}

.student-input:focus {
  border-color: #2f6b57;
  box-shadow: 0 0 0 3px rgba(47, 107, 87, 0.14);
}

.student-grade-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
}

.student-grade {
  height: 38px;
  padding: 0 6px;
  border: 1px solid #e5e7e3;
  border-radius: 9px;
  background: #fff;
  color: #4b5551;
  font: inherit;
  font-size: 13px;
  cursor: pointer;
  transition: border-color 0.16s ease, background 0.16s ease, color 0.16s ease;
}

.student-grade:hover:not(:disabled) {
  border-color: #cfdad7;
  background: #f7f9f8;
}

.student-grade.active {
  border-color: #2f6b57;
  background: #eef6f1;
  color: #2f6b57;
  font-weight: 600;
}

.student-grade:disabled {
  cursor: not-allowed;
  opacity: 0.6;
}

.student-actions {
  display: flex;
  gap: 10px;
  margin-top: 4px;
}

.student-cancel,
.student-submit {
  height: 46px;
  border-radius: 11px;
  font: inherit;
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.16s ease, border-color 0.16s ease, opacity 0.16s ease;
}

.student-cancel {
  flex: 1;
  border: 1px solid #e5e7e3;
  background: #fff;
  color: #6a706b;
}

.student-cancel:hover:not(:disabled) {
  border-color: #cfdad7;
  background: #f7f9f8;
}

.student-submit {
  flex: 1.4;
  border: 0;
  background: #2f6b57;
  color: #fff;
}

.student-submit:hover:not(:disabled) {
  background: #245444;
}

.student-cancel:focus-visible,
.student-submit:focus-visible,
.student-grade:focus-visible,
.student-option:focus-visible {
  outline: 3px solid rgba(47, 107, 87, 0.3);
  outline-offset: 2px;
}

.student-cancel:disabled,
.student-submit:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

@keyframes student-fade {
  from {
    opacity: 0;
  }

  to {
    opacity: 1;
  }
}

@keyframes student-rise {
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
  .student-card {
    padding: 22px 20px;
  }

  .student-title {
    font-size: 19px;
  }

  .student-grade-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (prefers-reduced-motion: reduce) {

  .student-overlay,
  .student-card {
    animation: none;
  }
}
</style>
