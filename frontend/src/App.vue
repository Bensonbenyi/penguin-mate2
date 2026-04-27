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

async function handleSend(payload) {
  await chatStore.sendCurrentMessage(payload)
}

async function handleRetry() {
  await chatStore.retryLastAction()
}

function handleOpenPrivate() {
  chatStore.openPrivateSession()
}
</script>

<template>
  <main class="flex h-[800px] w-[390px] flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
    <div class="border-b border-slate-200 bg-white p-3">
      <UserSwitcher :model-value="chatStore.currentUser" @update:model-value="handleSwitchUser" />
    </div>

    <div v-if="chatStore.errorMessage" class="flex items-center justify-between gap-2 bg-rose-50 px-3 py-2 text-xs text-rose-700">
      <p class="min-w-0 flex-1">{{ chatStore.errorMessage }}</p>
      <button
        v-if="chatStore.canRetry"
        class="rounded-md border border-rose-200 px-2 py-1 text-rose-700 transition hover:bg-rose-100"
        @click="handleRetry"
      >
        重试
      </button>
    </div>

    <section v-if="chatStore.loading" class="grid flex-1 place-items-center text-sm text-slate-500">
      加载中...
    </section>

    <section v-else class="flex-1">
      <div v-if="chatStore.currentView === 'sessions'" class="h-full bg-slate-50 p-3">
        <SessionList :sessions="chatStore.sessions" @open="handleOpenSession" />
      </div>

      <ChatWindow
        v-else
        :title="chatStore.currentConversationName"
        :messages="chatStore.currentMessages"
        :can-send="chatStore.canSendCurrentSession"
        :can-upload="chatStore.canUploadCurrentSession"
        :sending="chatStore.sending"
        :show-supplement-shortcut="chatStore.currentUser === 'admin' && chatStore.currentSession === 'group'"
        :hint="chatStore.sessionPermissionHint"
        :current-user-id="chatStore.activeUser.userId"
        @back="chatStore.backToSessions"
        @send="handleSend"
        @open-private="handleOpenPrivate"
      />
    </section>
  </main>
</template>
