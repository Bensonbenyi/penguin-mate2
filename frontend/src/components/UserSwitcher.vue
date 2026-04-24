<script setup>
const props = defineProps({
  modelValue: {
    type: String,
    required: true
  }
})

const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <div class="grid grid-cols-2 gap-2 rounded-xl bg-slate-100 p-2">
    <button
      class="rounded-lg px-3 py-2 text-sm font-semibold transition"
      :class="props.modelValue === 'user' ? 'bg-white text-slate-900 shadow' : 'text-slate-500'"
      @click="emit('update:modelValue', 'user')"
    >
      👤 参赛者
    </button>
    <button
      class="rounded-lg px-3 py-2 text-sm font-semibold transition"
      :class="props.modelValue === 'admin' ? 'bg-white text-slate-900 shadow' : 'text-slate-500'"
      @click="emit('update:modelValue', 'admin')"
    >
      👑 主办方
    </button>
  </div>
</template>
