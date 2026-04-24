<script setup>
import MessageBubble from './MessageBubble.vue'
import InputBar from './InputBar.vue'

const props = defineProps({
  title: {
    type: String,
    required: true
  },
  messages: {
    type: Array,
    required: true
  },
  canSend: {
    type: Boolean,
    default: false
  },
  hint: {
    type: String,
    default: ''
  },
  currentUserId: {
    type: String,
    required: true
  }
})

const emit = defineEmits(['back', 'send'])
</script>

<template>
  <section class="flex h-full flex-col bg-slate-50">
    <header class="flex h-14 items-center border-b border-slate-200 bg-white px-3">
      <button class="mr-2 rounded-lg px-2 py-1 text-slate-600 hover:bg-slate-100" @click="emit('back')">←</button>
      <h2 class="text-sm font-semibold text-slate-800">{{ props.title }}</h2>
    </header>

    <div class="flex-1 space-y-3 overflow-y-auto p-3">
      <MessageBubble
        v-for="message in props.messages"
        :key="message.id"
        :message="message"
        :current-user-id="props.currentUserId"
      />
    </div>

    <InputBar :disabled="!props.canSend" :hint="props.hint" @send="(text) => emit('send', text)" />
  </section>
</template>
