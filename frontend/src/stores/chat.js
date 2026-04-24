import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import { fetchInitData, sendGroupMessage } from '../api'

const USER_MAP = {
  user: { userId: 'user_001', username: '参赛者', roleLabel: '👤 参赛者' },
  admin: { userId: 'admin_001', username: '主办方', roleLabel: '👑 主办方' }
}

function getLatestContent(messages) {
  if (!messages || messages.length === 0) {
    return '暂无消息'
  }
  const latest = messages[messages.length - 1]
  return latest.content
}

export const useChatStore = defineStore('chat', () => {
  const initialized = ref(false)
  const loading = ref(false)
  const errorMessage = ref('')

  const currentUser = ref('user')
  const currentView = ref('sessions')
  const currentSession = ref('group')

  const groupMessages = ref([])
  const privateMessages = ref({ admin_001: [], user_001: [] })
  const pending = ref([])

  const activeUser = computed(() => USER_MAP[currentUser.value])

  const currentConversationName = computed(() => {
    if (currentSession.value === 'group') {
      return '🏆 腾讯PCG AI大赛交流群'
    }
    return '🐧 小Q'
  })

  const currentMessages = computed(() => {
    if (currentSession.value === 'group') {
      return groupMessages.value
    }
    return privateMessages.value[activeUser.value.userId] || []
  })

  const canSendCurrentSession = computed(() => {
    if (currentSession.value === 'group') {
      return true
    }
    return false
  })

  const sessionPermissionHint = computed(() => {
    if (currentSession.value === 'group') {
      return '群聊可发送消息（MVP阶段仅实现群聊发送）'
    }
    if (currentUser.value === 'admin') {
      return '主办方私信能力在后续阶段接入（本阶段只读）'
    }
    return '参赛者在小Q私信页为只读'
  })

  const sessions = computed(() => {
    const privateList = privateMessages.value[activeUser.value.userId] || []
    return [
      {
        id: 'group',
        title: '🏆 腾讯PCG AI大赛交流群',
        preview: getLatestContent(groupMessages.value)
      },
      {
        id: 'private',
        title: '🐧 小Q (private message)',
        preview: getLatestContent(privateList)
      }
    ]
  })

  async function initialize() {
    if (loading.value) {
      return
    }
    loading.value = true
    errorMessage.value = ''
    try {
      const data = await fetchInitData()
      groupMessages.value = data.group_messages || []
      privateMessages.value = data.private_messages || { admin_001: [], user_001: [] }
      pending.value = data.pending || []
      initialized.value = true
    } catch (error) {
      errorMessage.value = '初始化失败，请检查后端是否启动'
    } finally {
      loading.value = false
    }
  }

  function switchUser(nextUser) {
    if (!USER_MAP[nextUser]) {
      return
    }
    currentUser.value = nextUser
  }

  function openSession(sessionId) {
    currentSession.value = sessionId
    currentView.value = 'chat'
  }

  function backToSessions() {
    currentView.value = 'sessions'
  }

  async function sendCurrentMessage(rawContent) {
    const content = rawContent.trim()
    if (!content) {
      return
    }
    if (currentSession.value !== 'group') {
      errorMessage.value = '当前阶段仅支持群聊发送'
      return
    }

    errorMessage.value = ''
    const result = await sendGroupMessage({
      user_id: activeUser.value.userId,
      username: activeUser.value.username,
      content
    })

    if (result?.user_message) {
      groupMessages.value.push(result.user_message)
    }
    if (result?.xiaoq_reply) {
      groupMessages.value.push(result.xiaoq_reply)
    }
  }

  return {
    initialized,
    loading,
    errorMessage,
    currentUser,
    currentView,
    currentSession,
    groupMessages,
    privateMessages,
    pending,
    activeUser,
    currentConversationName,
    currentMessages,
    canSendCurrentSession,
    sessionPermissionHint,
    sessions,
    initialize,
    switchUser,
    openSession,
    backToSessions,
    sendCurrentMessage
  }
})
