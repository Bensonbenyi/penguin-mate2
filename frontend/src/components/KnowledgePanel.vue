<script setup>
import { computed } from 'vue'

const props = defineProps({
  items: {
    type: Array,
    required: true
  },
  loading: {
    type: Boolean,
    default: false
  },
  error: {
    type: String,
    default: ''
  }
})

function formatTime(value) {
  if (!value) {
    return '时间未知'
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value
  }
  return date.toLocaleString('zh-CN', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit'
  })
}

const emptyText = computed(() => {
  if (props.loading) {
    return '知识库加载中...'
  }
  if (props.error) {
    return props.error
  }
  return '知识库暂无内容'
})
</script>

<template>
  <section class="flex h-full min-h-0 flex-col bg-slate-50">
    <header class="border-b border-slate-200 bg-white px-4 py-3">
      <h2 class="text-sm font-semibold text-slate-800">📚 知识库内容</h2>
      <p class="mt-1 text-xs text-slate-500">参赛者与主办方均可查看已入库文档和补充信息</p>
    </header>

    <div class="min-h-0 flex-1 overflow-y-auto p-3">
      <div v-if="props.items.length > 0" class="space-y-3">
        <article
          v-for="item in props.items"
          :key="item.id"
          class="rounded-2xl border border-slate-200 bg-white p-3 shadow-sm"
        >
          <div class="mb-2 flex items-center justify-between gap-2 text-xs">
            <span
              class="rounded-full px-2 py-0.5 font-medium"
              :class="item.source === 'preset' ? 'bg-indigo-100 text-indigo-700' : 'bg-emerald-100 text-emerald-700'"
            >
              {{ item.source === 'preset' ? '预设文档' : '补充信息' }}
            </span>
            <time class="text-slate-400">{{ formatTime(item.uploaded_at) }}</time>
          </div>

          <p v-if="item.filename" class="mb-1 text-xs text-slate-500">来源文件：{{ item.filename }}</p>
          <p class="whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-700">{{ item.document }}</p>
        </article>
      </div>

      <p v-else class="pt-10 text-center text-xs text-slate-400">{{ emptyText }}</p>
    </div>
  </section>
</template>
