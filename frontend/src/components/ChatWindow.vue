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
  },
  pendingItems: {
    type: Array,
    default: () => []
  },
  showPendingPanel: {
    type: Boolean,
    default: false
  },
  selectedPendingId: {
    type: String,
    default: null
  }
})

const emit = defineEmits(['back', 'send', 'open-private', 'open-knowledge-editor', 'answer-pending'])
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

    <div
      v-if="props.showPendingPanel && props.pendingItems.length"
      class="border-b border-amber-200 bg-amber-50 px-3 py-2"
    >
      <div class="mb-1 flex items-center justify-between">
        <p class="text-xs font-semibold text-amber-900">待确认问题</p>
        <span class="text-[11px] text-amber-700">{{ props.pendingItems.length }} 条</span>
      </div>
      <div class="flex gap-2 overflow-x-auto pb-1">
        <article
          v-for="item in props.pendingItems"
          :key="item.id"
          class="w-64 shrink-0 rounded-lg border bg-white p-2 shadow-sm"
          :class="item.id === props.selectedPendingId ? 'border-amber-500' : 'border-amber-200'"
        >
          <div class="flex items-center justify-between gap-2">
            <p class="truncate text-xs font-semibold text-slate-800">{{ item.username }}</p>
            <span class="rounded bg-amber-100 px-1.5 py-0.5 text-[10px] text-amber-800">待确认</span>
          </div>
          <p class="mt-1 line-clamp-2 text-xs leading-relaxed text-slate-600">{{ item.question }}</p>
          <button
            class="mt-2 w-full rounded-md bg-slate-900 px-2 py-1.5 text-xs font-medium text-white transition hover:bg-slate-700"
            @click="emit('answer-pending', item.id)"
          >
            回答这条
          </button>
        </article>
      </div>
    </div>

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
