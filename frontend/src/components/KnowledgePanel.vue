<script setup>
const props = defineProps({
  content: {
    type: String,
    default: ''
  },
  loading: {
    type: Boolean,
    default: false
  },
  error: {
    type: String,
    default: ''
  },
  updatedAt: {
    type: String,
    default: null
  }
})
</script>

<template>
  <section class="flex h-full min-h-0 flex-col bg-slate-50">
    <header class="border-b border-slate-200 bg-white px-4 py-3">
      <h2 class="text-sm font-semibold text-slate-800">📚 知识库内容</h2>
      <p class="mt-1 text-xs text-slate-500">
        {{ props.updatedAt ? `最近更新：${props.updatedAt}` : '参赛者与主办方均可查看当前知识库' }}
      </p>
    </header>

    <div class="min-h-0 flex-1 overflow-y-auto p-3">
      <div v-if="props.loading" class="pt-10 text-center text-xs text-slate-400">知识库加载中...</div>
      <div v-else-if="props.error" class="pt-10 text-center text-xs text-rose-400">{{ props.error }}</div>
      <div v-else-if="props.content.trim()" class="rounded-2xl border border-slate-200 bg-white p-4 shadow-sm">
        <p class="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-700">{{ props.content }}</p>
      </div>
      <p v-else class="pt-10 text-center text-xs text-slate-400">知识库暂无内容</p>
    </div>
  </section>
</template>
