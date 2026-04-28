<script setup>
import { computed } from 'vue'

const props = defineProps({
  message: {
    type: Object,
    required: true
  },
  currentUserId: {
    type: String,
    required: true
  }
})

const isThinking = computed(() => Boolean(props.message.is_thinking))
const isSelf = computed(() => !isThinking.value && props.message.user_id === props.currentUserId)
const isXiaoQ = computed(() => props.message.avatar === 'xiaoq' || props.message.username === '小Q')
const isUncertainXiaoQ = computed(
  () =>
    isXiaoQ.value &&
    !isThinking.value &&
    (props.message.answer_source === 'pending_required' ||
      props.message.has_answer === false ||
      props.message.confidence === 'low')
)

const sourceLabel = computed(() => {
  const labels = {
    knowledge_base: '依据：知识库',
    pending_required: '不确定，已升级主办方',
    organizer_confirmed: '主办方已确认',
    ai_unavailable: 'AI 暂不可用'
  }
  return labels[props.message.answer_source] || ''
})

const bubbleClass = computed(() => {
  if (isSelf.value) {
    return 'bg-sky-500 text-white'
  }
  if (isThinking.value) {
    return 'bg-sky-100 text-slate-700'
  }
  if (isUncertainXiaoQ.value) {
    return 'bg-slate-200 text-slate-700'
  }
  if (isXiaoQ.value) {
    return 'bg-sky-100 text-slate-800'
  }
  return 'bg-white text-slate-800'
})
</script>

<template>
  <div class="flex" :class="isSelf ? 'justify-end' : 'justify-start'">
    <div class="max-w-[80%]">
      <p class="mb-1 text-xs text-slate-500">{{ message.username }} · {{ message.timestamp || '--:--' }}</p>
      <div class="rounded-2xl px-3 py-2 text-sm leading-relaxed" :class="bubbleClass">
        <div v-if="isThinking" class="thinking-dots" aria-label="小Q 正在思考">
          <span class="thinking-dot" />
          <span class="thinking-dot" />
          <span class="thinking-dot" />
        </div>
        <template v-else>{{ message.content }}</template>
      </div>
      <p
        v-if="sourceLabel"
        class="mt-1 text-[11px] font-medium"
        :class="message.answer_source === 'organizer_confirmed' ? 'text-emerald-700' : 'text-slate-500'"
      >
        {{ sourceLabel }}
      </p>
    </div>
  </div>
</template>
