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
  canMention: {
    type: Boolean,
    default: false
  },
  sending: {
    type: Boolean,
    default: false
  },
  onlyMentionMode: {
    type: Boolean,
    default: false
  },
  showMentionOnlyToggle: {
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
  },
  pendingActionLoadingId: {
    type: String,
    default: null
  }
})

const emit = defineEmits([
  'back',
  'send',
  'toggle-only-mention',
  'open-private',
  'open-knowledge-editor',
  'answer-pending',
  'ignore-pending'
])
const messageContainerRef = ref(null)
const pendingToIgnore = ref(null)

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

function openIgnoreConfirm(item) {
  pendingToIgnore.value = item
}

function closeIgnoreConfirm() {
  pendingToIgnore.value = null
}

function confirmIgnorePending() {
  if (!pendingToIgnore.value) {
    return
  }
  emit('ignore-pending', pendingToIgnore.value.id)
  pendingToIgnore.value = null
}
</script>

<template>
  <section class="relative flex h-full min-h-0 flex-col bg-slate-50">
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
      v-if="props.showMentionOnlyToggle"
      class="flex items-center justify-between border-b border-slate-200 bg-white px-3 py-2"
    >
      <span class="text-xs font-semibold text-slate-700">仅@小Q</span>
      <button
        type="button"
        role="switch"
        :aria-checked="props.onlyMentionMode"
        class="relative h-6 w-11 rounded-full transition"
        :class="props.onlyMentionMode ? 'bg-sky-500' : 'bg-slate-300'"
        @click="emit('toggle-only-mention')"
      >
        <span
          class="absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-white shadow-sm transition"
          :class="props.onlyMentionMode ? 'translate-x-5' : 'translate-x-0'"
        />
      </button>
    </div>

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
          <div class="mt-2 grid grid-cols-[1fr_auto] gap-2">
            <button
              class="rounded-md bg-slate-900 px-2 py-1.5 text-xs font-medium text-white transition hover:bg-slate-700 disabled:bg-slate-300"
              :disabled="props.pendingActionLoadingId === item.id"
              @click="emit('answer-pending', item.id)"
            >
              回答
            </button>
            <button
              class="rounded-md border border-slate-200 px-2 py-1.5 text-xs font-medium text-slate-500 transition hover:border-rose-200 hover:bg-rose-50 hover:text-rose-600 disabled:bg-slate-100"
              :disabled="props.pendingActionLoadingId === item.id"
              @click="openIgnoreConfirm(item)"
            >
              忽略
            </button>
          </div>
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
      :can-mention="props.canMention"
      :sending="props.sending"
      :hint="props.hint"
      @send="(payload) => emit('send', payload)"
    />
    <div v-else class="border-t border-slate-200 bg-white px-3 py-4">
      <p class="text-xs text-slate-500">{{ props.hint }}</p>
    </div>

    <div
      v-if="pendingToIgnore"
      class="absolute inset-0 z-20 grid place-items-center bg-slate-950/35 px-5"
    >
      <div class="w-full rounded-xl bg-white p-4 shadow-2xl">
        <p class="text-sm font-semibold text-slate-900">确认丢弃此问题？</p>
        <p class="mt-2 line-clamp-3 text-xs leading-relaxed text-slate-600">
          {{ pendingToIgnore.question }}
        </p>
        <div class="mt-4 grid grid-cols-2 gap-2">
          <button
            class="rounded-lg border border-slate-200 px-3 py-2 text-sm font-medium text-slate-600 transition hover:bg-slate-50"
            @click="closeIgnoreConfirm"
          >
            取消
          </button>
          <button
            class="rounded-lg bg-rose-500 px-3 py-2 text-sm font-semibold text-white transition hover:bg-rose-600"
            @click="confirmIgnorePending"
          >
            确认丢弃
          </button>
        </div>
      </div>
    </div>
  </section>
</template>
