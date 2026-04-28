<script setup>
import { onMounted } from 'vue'

import ChatWindow from './components/ChatWindow.vue'
import KnowledgeEditor from './components/KnowledgeEditor.vue'
import KnowledgePanel from './components/KnowledgePanel.vue'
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

function handleOpenKnowledgeEditor() {
  chatStore.openKnowledgeEditor()
}

function handleSwitchHomeTab(tab) {
  chatStore.setSessionHomeTab(tab)
}
</script>

<template>
  <main class="flex h-[min(800px,calc(100vh-32px))] w-[min(390px,calc(100vw-32px))] flex-col overflow-hidden rounded-3xl border border-slate-200 bg-white shadow-2xl">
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

    <section v-else class="flex-1 min-h-0">
      <KnowledgeEditor
        v-if="chatStore.currentView === 'knowledge-editor'"
        class="h-full"
        :content="chatStore.knowledgeContent"
        :saving="chatStore.knowledgeSaving"
        :error="chatStore.knowledgeSaveError"
        :save-success="chatStore.knowledgeSaveSuccess"
        :updated-at="chatStore.knowledgeUpdatedAtLabel"
        @close="chatStore.closeKnowledgeEditor"
        @save="chatStore.saveKnowledgeText"
        @return-group="chatStore.returnToGroupTest"
      />
      <div v-else-if="chatStore.currentView === 'sessions'" class="flex h-full min-h-0 flex-col bg-slate-50">
        <div class="min-h-0 flex-1 p-3">
          <SessionList
            v-if="chatStore.sessionHomeTab === 'sessions'"
            class="h-full"
            :sessions="chatStore.sessions"
            @open="handleOpenSession"
          />
          <KnowledgePanel
            v-else
            class="h-full"
            :content="chatStore.knowledgeContent"
            :loading="chatStore.knowledgeLoading"
            :error="chatStore.knowledgeError"
            :updated-at="chatStore.knowledgeUpdatedAtLabel"
          />
        </div>
        <footer class="grid grid-cols-2 gap-2 border-t border-slate-200 bg-white p-3">
          <button
            class="rounded-xl px-3 py-2 text-sm font-medium transition"
            :class="
              chatStore.sessionHomeTab === 'sessions'
                ? 'bg-sky-500 text-white'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            "
            @click="handleSwitchHomeTab('sessions')"
          >
            会话
          </button>
          <button
            class="rounded-xl px-3 py-2 text-sm font-medium transition"
            :class="
              chatStore.sessionHomeTab === 'knowledge'
                ? 'bg-sky-500 text-white'
                : 'bg-slate-100 text-slate-600 hover:bg-slate-200'
            "
            @click="handleSwitchHomeTab('knowledge')"
          >
            知识库
          </button>
        </footer>
      </div>

      <ChatWindow
        v-else
        :title="chatStore.currentConversationName"
        :messages="chatStore.currentMessages"
        :can-send="chatStore.canSendCurrentSession"
        :can-upload="chatStore.canUploadCurrentSession"
        :can-mention="chatStore.currentSession === 'group'"
        :sending="chatStore.currentInputSending"
        :only-mention-mode="chatStore.onlyMentionMode"
        :show-mention-only-toggle="chatStore.currentSession === 'group'"
        :show-supplement-shortcut="chatStore.currentUser === 'admin' && chatStore.currentSession === 'group'"
        :show-knowledge-editor-shortcut="chatStore.currentUser === 'admin' && chatStore.currentSession === 'group'"
        :hint="chatStore.sessionPermissionHint"
        :current-user-id="chatStore.activeUser.userId"
        :pending-items="chatStore.pendingForAdmin"
        :show-pending-panel="chatStore.currentUser === 'admin' && chatStore.currentSession === 'group'"
        :selected-pending-id="chatStore.selectedPending?.id"
        :pending-action-loading-id="chatStore.pendingActionLoadingId"
        @back="chatStore.backToSessions"
        @send="handleSend"
        @toggle-only-mention="chatStore.toggleOnlyMentionMode"
        @open-private="handleOpenPrivate"
        @open-knowledge-editor="handleOpenKnowledgeEditor"
        @answer-pending="chatStore.answerPending"
        @ignore-pending="chatStore.ignorePending"
      />
    </section>
  </main>
</template>
