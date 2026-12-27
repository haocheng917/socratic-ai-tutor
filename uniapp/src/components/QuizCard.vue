<script setup>
import { computed, ref } from 'vue'
import { renderMarkdown } from '../utils/markdown'

const props = defineProps({
  quiz: { type: Object, required: true },
  disabled: { type: Boolean, default: false },
})

const emit = defineEmits(['submit'])

const selectedKeys = ref([])
const submitted = ref(false)

const isMultiple = computed(() => props.quiz?.type === 'multiple_choice')
const options = computed(() => (
  Array.isArray(props.quiz?.options) ? props.quiz.options : []
))
const typeLabel = computed(() => (isMultiple.value ? '多选题' : '单选题'))
const locked = computed(() => props.disabled || submitted.value)
const canSubmit = computed(() => !locked.value && selectedKeys.value.length > 0)

function isSelected(key) {
  return selectedKeys.value.includes(key)
}

function toggleOption(key) {
  if (locked.value) return

  if (!isMultiple.value) {
    selectedKeys.value = [key]
    return
  }

  selectedKeys.value = isSelected(key)
    ? selectedKeys.value.filter((item) => item !== key)
    : [...selectedKeys.value, key]
}

function submit() {
  if (!canSubmit.value) return
  submitted.value = true
  emit('submit', {
    id: props.quiz.id,
    answer: selectedKeys.value.join(','),
  })
}
</script>

<template>
  <div class="quiz-card" role="group" :aria-label="`${typeLabel}，第 ${quiz.id} 题`">
    <div class="quiz-head">
      <span class="quiz-type">{{ typeLabel }}</span>
      <span class="quiz-id">第 {{ quiz.id }} 题</span>
    </div>

    <div class="quiz-question markdown-body" v-html="renderMarkdown(quiz.question || '')"></div>

    <div class="quiz-options" :role="isMultiple ? 'group' : 'radiogroup'">
      <button v-for="option in options" :key="option.key" type="button" class="quiz-option"
        :class="{ selected: isSelected(option.key), multiple: isMultiple }" :disabled="locked"
        :role="isMultiple ? 'checkbox' : 'radio'" :aria-checked="isSelected(option.key)"
        @click="toggleOption(option.key)">
        <span class="quiz-option-marker" aria-hidden="true"></span>
        <span class="quiz-option-key">{{ option.key }}</span>
        <view class="quiz-option-content markdown-body" v-html="renderMarkdown(option.content || '')"></view>
      </button>
    </div>

    <button class="quiz-submit" type="button" :disabled="!canSubmit" @click="submit">
      {{ submitted ? '答案已提交' : '提交答案' }}
    </button>
  </div>
</template>

<style scoped>
.quiz-card {
  flex: 1;
  min-width: 0;
  max-width: min(80%, 640px);
  padding: 14px 15px 15px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: var(--surface);
  color: var(--ink-soft);
}

.quiz-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
}

.quiz-type {
  display: inline-flex;
  align-items: center;
  height: 22px;
  padding: 0 8px;
  border-radius: 999px;
  background: var(--accent-soft);
  color: var(--accent-strong);
  font-size: 11.5px;
  font-weight: 600;
}

.quiz-id {
  color: var(--muted-soft);
  font-size: 12px;
}

.quiz-question {
  margin-bottom: 12px;
  color: var(--ink);
  font-size: 15px;
  line-height: 1.7;
  word-break: break-word;
}

.quiz-options {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.quiz-option {
  display: flex;
  align-items: flex-start;
  gap: 9px;
  width: 100%;
  padding: 9px 11px;
  border: 1px solid var(--line);
  border-radius: 9px;
  background: var(--surface-soft);
  color: var(--ink-soft);
  font: inherit;
  font-size: 14px;
  line-height: 1.6;
  text-align: left;
  transition: border-color 0.15s ease, background 0.15s ease, color 0.15s ease;
}

.quiz-option:hover:not(:disabled) {
  border-color: var(--accent);
  background: var(--accent-soft);
}

.quiz-option.selected {
  border-color: var(--accent);
  background: var(--accent-soft);
  color: var(--accent-strong);
}

.quiz-option:disabled {
  cursor: default;
}

.quiz-option-marker {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  width: 16px;
  height: 16px;
  margin-top: 2px;
  border: 1.5px solid var(--muted-soft);
  border-radius: 50%;
  background: #fff;
}

.quiz-option.multiple .quiz-option-marker {
  border-radius: 4px;
}

.quiz-option.selected .quiz-option-marker {
  border-color: var(--accent);
  background: var(--accent);
}

.quiz-option.selected .quiz-option-marker::after {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #fff;
  content: '';
}

.quiz-option.multiple.selected .quiz-option-marker::after {
  border-radius: 1px;
}

.quiz-option-key {
  flex: none;
  color: var(--muted);
  font-weight: 600;
}

.quiz-option.selected .quiz-option-key {
  color: var(--accent-strong);
}

.quiz-option-content {
  flex: 1;
  min-width: 0;
  word-break: break-word;
}

.quiz-submit {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 38px;
  margin-top: 12px;
  border: 1px solid var(--accent);
  border-radius: 9px;
  background: var(--accent);
  color: #fff;
  font: inherit;
  font-size: 13.5px;
  font-weight: 600;
  transition: border-color 0.15s ease, background 0.15s ease;
}

.quiz-submit:hover:not(:disabled) {
  border-color: var(--accent-strong);
  background: var(--accent-strong);
}

.quiz-submit:disabled {
  cursor: not-allowed;
  opacity: 0.55;
}
</style>
