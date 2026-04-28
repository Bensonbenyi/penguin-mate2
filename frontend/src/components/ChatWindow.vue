<script setup>
import { nextTick, ref, watch } from 'vue'

import MessageBubble from './MessageBubble.vue'
import InputBar from './InputBar.vue'

const props = defineProps({
  title: {
    type: String,
    required: true
  },
  messages: {
    type: Array,
    required: true
  },
  canSend: {
    type: Boolean,
    default: false
  },
  canUpload: {
    type: Boolean,
    default: false
  },
  sending: {
    type: Boolean,
    default: false
  },
  showSupplementShortcut: {
    type: Boolean,
    default: false
  },
  showKnowledgeEditorShortcut: {
    type: Boolean,
    default: false
  },
  hint: {
    type: String,
    default: ''
  },
  currentUserId: {
    type: String,
    required: true
  }
})

const emit = defineEmits(['back', 'send', 'open-private', 'open-knowledge-editor'])
const messageContainerRef = ref(null)

watch(
  () => props.messages.length,
  async () => {
    await nextTick()
    const container = messageContainerRef.value
    if (container) {
      container.scrollTop = container.scrollHeight
    }
  },
  { immediate: true }
)
</script>

<template>
  <section class="flex h-full min-h-0 flex-col bg-slate-50">
    <header class="flex h-14 items-center border-b border-slate-200 bg-white px-3">
      <button class="mr-2 rounded-lg px-2 py-1 text-slate-600 hover:bg-slate-100" @click="emit('back')">←</button>
      <h2 class="text-sm font-semibold text-slate-800">{{ props.title }}</h2>
      <div class="ml-auto flex items-center gap-1">
        <button
          v-if="props.showSupplementShortcut"
          class="rounded-lg px-2 py-1 text-sm text-slate-600 hover:bg-slate-100"
          @click="emit('open-private')"
        >
          📎 补充信息
        </button>
        <button
          v-if="props.showKnowledgeEditorShortcut"
          class="rounded-lg px-2 py-1 text-sm text-slate-600 hover:bg-slate-100"
          @click="emit('open-knowledge-editor')"
        >
          📝 知识库
        </button>
      </div>
    </header>

    <div ref="messageContainerRef" class="min-h-0 flex-1 space-y-3 overflow-y-auto overscroll-contain p-3">
      <MessageBubble
        v-for="message in props.messages"
        :key="message.id"
        :message="message"
        :current-user-id="props.currentUserId"
      />

      <p v-if="props.messages.length === 0" class="pt-10 text-center text-xs text-slate-400">
        暂无消息
      </p>
    </div>

    <InputBar
      v-if="props.canSend"
      :disabled="!props.canSend"
      :can-upload="props.canUpload"
      :sending="props.sending"
      :hint="props.hint"
      @send="(payload) => emit('send', payload)"
    />
    <div v-else class="border-t border-slate-200 bg-white px-3 py-4">
      <p class="text-xs text-slate-500">{{ props.hint }}</p>
    </div>
  </section>
</template>
