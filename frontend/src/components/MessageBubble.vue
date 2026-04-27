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
    (props.message.has_answer === false || props.message.confidence === 'low')
)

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
    </div>
  </div>
</template>
