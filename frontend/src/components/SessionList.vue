<script setup>
const props = defineProps({
  sessions: {
    type: Array,
    required: true
  }
})

const emit = defineEmits(['open'])
</script>

<template>
  <div class="space-y-3">
    <button
      v-for="session in props.sessions"
      :key="session.id"
      class="w-full rounded-2xl border border-slate-200 bg-white p-4 text-left shadow-sm transition hover:border-sky-300 hover:shadow"
      @click="emit('open', session.id)"
    >
      <p class="font-semibold text-slate-900">{{ session.title }}</p>
      <p class="mt-1 truncate text-sm text-slate-500">{{ session.preview }}</p>
    </button>
  </div>
</template>
