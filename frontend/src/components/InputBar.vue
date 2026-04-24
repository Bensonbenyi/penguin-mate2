<script setup>
import { ref } from 'vue'

const props = defineProps({
  disabled: {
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

function submit() {
  if (props.disabled) {
    return
  }
  const text = input.value.trim()
  if (!text) {
    return
  }
  emit('send', text)
  input.value = ''
}
</script>

<template>
  <div class="border-t border-slate-200 bg-white p-3">
    <div class="flex items-center gap-2">
      <input
        v-model="input"
        type="text"
        class="h-10 flex-1 rounded-xl border border-slate-300 px-3 text-sm outline-none focus:border-sky-400 disabled:bg-slate-100"
        :disabled="props.disabled"
        placeholder="输入消息..."
        @keydown.enter="submit"
      />
      <button
        class="h-10 rounded-xl bg-sky-500 px-4 text-sm font-semibold text-white disabled:bg-slate-300"
        :disabled="props.disabled"
        @click="submit"
      >
        发送
      </button>
    </div>
    <p class="mt-2 text-xs text-slate-500">{{ props.hint }}</p>
  </div>
</template>
