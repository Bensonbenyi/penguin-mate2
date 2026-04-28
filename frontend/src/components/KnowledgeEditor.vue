<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  content: {
    type: String,
    default: ''
  },
  saving: {
    type: Boolean,
    default: false
  },
  error: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['close', 'save'])

const draft = ref(props.content)

watch(
  () => props.content,
  (val) => {
    draft.value = val
  }
)

function handleSave() {
  emit('save', draft.value)
}
</script>

<template>
  <section class="flex h-full min-h-0 flex-col bg-slate-50">
    <header class="flex h-14 items-center border-b border-slate-200 bg-white px-3">
      <button class="mr-2 rounded-lg px-2 py-1 text-slate-600 hover:bg-slate-100" @click="emit('close')">←</button>
      <h2 class="text-sm font-semibold text-slate-800">📝 编辑知识库</h2>
      <button
        class="ml-auto rounded-lg bg-sky-500 px-3 py-1.5 text-sm font-medium text-white transition hover:bg-sky-600 disabled:opacity-50"
        :disabled="props.saving"
        @click="handleSave"
      >
        {{ props.saving ? '保存中...' : '更新' }}
      </button>
    </header>

    <div v-if="props.error" class="bg-rose-50 px-3 py-2 text-xs text-rose-700">
      {{ props.error }}
    </div>

    <div class="min-h-0 flex-1 p-3">
      <textarea
        v-model="draft"
        class="h-full w-full resize-none rounded-2xl border border-slate-200 bg-white p-3 text-sm leading-relaxed text-slate-700 outline-none focus:border-sky-400 focus:ring-1 focus:ring-sky-400"
        placeholder="在此输入知识库内容..."
        :disabled="props.saving"
      />
    </div>
  </section>
</template>
