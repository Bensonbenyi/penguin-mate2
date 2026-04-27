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
      <div class="flex items-center gap-3">
        <div class="grid h-10 w-10 place-items-center rounded-full bg-slate-100 text-lg">
          {{ session.id === 'group' ? '🏆' : '🐧' }}
        </div>
        <div class="min-w-0 flex-1">
          <p class="font-semibold text-slate-900">{{ session.title }}</p>
          <p class="mt-1 truncate text-sm text-slate-500">{{ session.preview }}</p>
        </div>
      </div>
    </button>
  </div>
</template>
