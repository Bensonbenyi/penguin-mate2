<script setup>
import { onMounted } from 'vue'

import ChatWindow from './components/ChatWindow.vue'
import SessionList from './components/SessionList.vue'
import UserSwitcher from './components/UserSwitcher.vue'
import { useChatStore } from './stores/chat'

const chatStore = useChatStore()

onMounted(async () => {
  await chatStore.initialize()
})

function handleSwitchUser(nextUser) {
  chatStore.switchUser(nextUser)
}

function handleOpenSession(sessionId) {
  chatStore.openSession(sessionId)
}

async function handleSend(content) {
  try {
    await chatStore.sendCurrentMessage(content)
  } catch (error) {
    if (error?.code === 'ECONNABORTED') {
      chatStore.errorMessage = '发送超时：AI处理较慢，请稍后重试'
      return
    }
    chatStore.errorMessage = '发送失败，请稍后重试'
  }
}
</script>

<template>
  <main class="w-[390px] h-[800px] overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
    <div class="border-b border-slate-200 bg-white p-3">
      <UserSwitcher :model-value="chatStore.currentUser" @update:model-value="handleSwitchUser" />
    </div>

    <p v-if="chatStore.errorMessage" class="bg-rose-50 px-3 py-2 text-xs text-rose-700">
      {{ chatStore.errorMessage }}
    </p>

    <section v-if="chatStore.loading" class="grid h-[calc(800px-80px)] place-items-center text-sm text-slate-500">
      加载中...
    </section>

    <section v-else class="h-[calc(800px-80px)]">
      <div v-if="chatStore.currentView === 'sessions'" class="h-full bg-slate-50 p-3">
        <SessionList :sessions="chatStore.sessions" @open="handleOpenSession" />
      </div>

      <ChatWindow
        v-else
        :title="chatStore.currentConversationName"
        :messages="chatStore.currentMessages"
        :can-send="chatStore.canSendCurrentSession"
        :hint="chatStore.sessionPermissionHint"
        :current-user-id="chatStore.activeUser.userId"
        @back="chatStore.backToSessions"
        @send="handleSend"
      />
    </section>
  </main>
</template>
