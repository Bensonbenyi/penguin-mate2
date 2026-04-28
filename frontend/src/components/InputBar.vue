<script setup>
import { computed, nextTick, ref } from 'vue'

const props = defineProps({
  disabled: {
    type: Boolean,
    default: false
  },
  canUpload: {
    type: Boolean,
    default: false
  },
  canMention: {
    type: Boolean,
    default: false
  },
  sending: {
    type: Boolean,
    default: false
  },
  hint: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['send'])
const input = ref('')
const selectedFile = ref(null)
const fileInputRef = ref(null)
const textInputRef = ref(null)
const isComposing = ref(false)
const lastCompositionEndAt = ref(0)
const cursorPosition = ref(0)

const mentionMatch = computed(() => {
  if (!props.canMention || props.disabled || props.sending) {
    return null
  }
  const beforeCursor = input.value.slice(0, cursorPosition.value)
  return beforeCursor.match(/(^|\s)@(?:小[qQ]?)?$/)
})

const showMentionOption = computed(() => Boolean(mentionMatch.value))

function submit() {
  if (props.disabled) {
    return
  }
  const text = input.value.trim()
  if (!text && !selectedFile.value) {
    return
  }
  emit('send', { text, file: selectedFile.value })
  input.value = ''
  selectedFile.value = null
  if (fileInputRef.value) {
    fileInputRef.value.value = ''
  }
}

function handleEnter(event) {
  if (
    isComposing.value ||
    event.isComposing ||
    event.keyCode === 229 ||
    Date.now() - lastCompositionEndAt.value < 50
  ) {
    return
  }
  event.preventDefault()
  submit()
}

function handleCompositionStart() {
  isComposing.value = true
}

function handleCompositionEnd() {
  isComposing.value = false
  lastCompositionEndAt.value = Date.now()
}

function updateCursorPosition(event) {
  const target = event?.target || textInputRef.value
  cursorPosition.value = target?.selectionStart ?? input.value.length
}

async function insertXiaoqMention() {
  const match = mentionMatch.value
  if (!match) {
    return
  }
  const cursor = cursorPosition.value
  const start = cursor - match[0].length
  const prefix = input.value.slice(0, start)
  const suffix = input.value.slice(cursor)
  const spacer = prefix && !prefix.endsWith(' ') ? ' ' : ''
  const nextPrefix = `${prefix}${spacer}@小Q `
  input.value = `${nextPrefix}${suffix.trimStart()}`
  cursorPosition.value = nextPrefix.length
  await nextTick()
  textInputRef.value?.focus()
  textInputRef.value?.setSelectionRange(cursorPosition.value, cursorPosition.value)
}

function triggerFileInput() {
  if (!props.canUpload || props.disabled || props.sending) {
    return
  }
  fileInputRef.value?.click()
}

function onFileChange(event) {
  const file = event.target.files?.[0] || null
  selectedFile.value = file
}

function clearSelectedFile() {
  selectedFile.value = null
  if (fileInputRef.value) {
    fileInputRef.value.value = ''
  }
}
</script>

<template>
  <div class="border-t border-slate-200 bg-white p-3">
    <input
      ref="fileInputRef"
      type="file"
      class="hidden"
      accept=".csv,.xlsx"
      @change="onFileChange"
    />

    <div v-if="selectedFile" class="mb-2 flex items-center justify-between rounded-lg bg-slate-100 px-2 py-1 text-xs text-slate-600">
      <span class="truncate">📄 {{ selectedFile.name }}</span>
      <button class="ml-2 rounded px-1 text-slate-500 hover:bg-slate-200" @click="clearSelectedFile">移除</button>
    </div>

    <div class="relative flex items-center gap-2">
      <div
        v-if="showMentionOption"
        class="absolute bottom-12 left-0 z-10 w-44 rounded-lg border border-sky-100 bg-white p-1 shadow-lg"
      >
        <button
          type="button"
          class="flex w-full items-center gap-2 rounded-md px-2 py-2 text-left text-sm text-slate-800 transition hover:bg-sky-50"
          @mousedown.prevent="insertXiaoqMention"
        >
          <span class="grid h-6 w-6 place-items-center rounded-full bg-sky-500 text-xs font-semibold text-white">Q</span>
          <span class="font-medium">@小Q</span>
        </button>
      </div>
      <button
        v-if="props.canUpload"
        class="h-10 rounded-xl border border-slate-300 px-3 text-xs font-semibold text-slate-700 transition hover:bg-slate-100 disabled:bg-slate-100 disabled:text-slate-400"
        :disabled="props.disabled || props.sending"
        @click="triggerFileInput"
      >
        📄 上传
      </button>
      <input
        ref="textInputRef"
        v-model="input"
        type="text"
        class="h-10 flex-1 rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-sky-400 disabled:bg-slate-100"
        :disabled="props.disabled || props.sending"
        :placeholder="props.canUpload ? '输入补充内容（可选）...' : '输入消息...'"
        @compositionstart="handleCompositionStart"
        @compositionend="handleCompositionEnd"
        @input="updateCursorPosition"
        @click="updateCursorPosition"
        @keyup="updateCursorPosition"
        @keydown.enter="handleEnter"
      />
      <button
        class="h-10 rounded-xl bg-sky-500 px-4 text-sm font-semibold text-white disabled:bg-slate-300"
        :disabled="props.disabled || props.sending"
        @click="submit"
      >
        {{ props.sending ? '发送中...' : '发送' }}
      </button>
    </div>
    <p class="mt-2 text-xs text-slate-500">{{ props.hint }}</p>
  </div>
</template>
