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

const isSelf = computed(() => props.message.user_id === props.currentUserId)
const isXiaoQ = computed(() => props.message.avatar === 'xiaoq' || props.message.username === '小Q')
</script>

<template>
  <div class="flex" :class="isSelf ? 'justify-end' : 'justify-start'">
    <div class="max-w-[80%]">
      <p class="mb-1 text-xs text-slate-500">{{ message.username }} · {{ message.timestamp }}</p>
      <div
        class="rounded-2xl px-3 py-2 text-sm leading-relaxed"
        :class="isSelf ? 'bg-sky-500 text-white' : isXiaoQ ? 'bg-sky-100 text-slate-800' : 'bg-white text-slate-800'"
      >
        {{ message.content }}
      </div>
    </div>
  </div>
</template>
