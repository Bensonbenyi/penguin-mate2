import { computed, ref } from 'vue'
import { defineStore } from 'pinia'

import {
  fetchInitData,
  fetchKnowledgeBase,
  ignorePendingQuestion,
  sendAdminPrivateMessage,
  sendGroupMessage,
  setDemoRole,
  updateKnowledgeBase
} from '../api'

const USER_MAP = {
  user: { userId: 'user_001', username: '参赛者', roleLabel: '👤 参赛者' },
  admin: { userId: 'admin_001', username: '主办方', roleLabel: '👑 主办方' }
}

function defaultPrivateMessages() {
  return { admin_001: [], user_001: [] }
}

function normalizePrivateMessages(payload) {
  return {
    admin_001: Array.isArray(payload?.admin_001) ? payload.admin_001 : [],
    user_001: Array.isArray(payload?.user_001) ? payload.user_001 : []
  }
}

function latestMessage(messages) {
  if (!Array.isArray(messages) || messages.length === 0) {
    return null
  }
  return messages[messages.length - 1]
}

function sessionPreview(messages) {
  const latest = latestMessage(messages)
  if (!latest) {
    return '暂无消息'
  }
  if (latest.is_thinking) {
    return '小Q 正在思考...'
  }
  return latest.content
}

function hhmmNow() {
  const now = new Date()
  const hh = String(now.getHours()).padStart(2, '0')
  const mm = String(now.getMinutes()).padStart(2, '0')
  return `${hh}:${mm}`
}

function createLocalId(prefix) {
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 8)}`
}

function messageMentionsXiaoq(content) {
  return /@\s*小\s*q(?=$|\s|[，,。！？!?]|[^\x00-\x7F])/i.test(content)
}

function createThinkingMessage(id) {
  return {
    id,
    username: '小Q',
    avatar: 'xiaoq',
    content: '',
    timestamp: hhmmNow(),
    type: 'xiaoq',
    is_thinking: true
  }
}

function readApiDetail(error) {
  const detail = error?.response?.data?.detail
  return typeof detail === 'string' ? detail : ''
}

function buildErrorMessage(error, fallback) {
  const detail = readApiDetail(error)
  if (error?.code === 'ECONNABORTED') {
    return '请求超时，AI 处理可能较慢，请点击重试。'
  }
  if (!error?.response) {
    return '网络连接失败，请检查后端服务后点击重试。'
  }
  if (detail.includes('10MB')) {
    return '上传失败：文件超过 10MB，请压缩后重试。'
  }
  if (detail.includes('only CSV/XLSX files are supported')) {
    return '上传失败：仅支持 CSV/XLSX 文件。'
  }
  if (detail.includes('failed to update knowledge base')) {
    return '知识库更新失败，请稍后点击重试。'
  }
  if (detail) {
    return `请求失败：${detail}。请点击重试。`
  }
  return `${fallback}请点击重试。`
}

function normalizeSendPayload(payload) {
  if (typeof payload === 'string') {
    return { text: payload.trim(), file: null }
  }
  const text = typeof payload?.text === 'string' ? payload.text.trim() : ''
  const file = payload?.file || null
  return { text, file }
}

export const useChatStore = defineStore('chat', () => {
  const initialized = ref(false)
  const loading = ref(false)
  const sending = ref(false)
  const errorMessage = ref('')
  const lastFailedAction = ref(null)
  const knowledgeLoading = ref(false)
  const knowledgeError = ref('')
  const knowledgeContent = ref('')
  const knowledgeUpdatedAt = ref(null)
  const knowledgeVersion = ref(0)
  const knowledgeSaving = ref(false)
  const knowledgeSaveError = ref('')
  const knowledgeSaveSuccess = ref('')

  const currentUser = ref('user')
  const currentView = ref('sessions')
  const currentSession = ref('group')
  const sessionHomeTab = ref('sessions')

  const groupMessages = ref([])
  const privateMessages = ref(defaultPrivateMessages())
  const pending = ref([])
  const knowledgeItems = ref([])
  const selectedPendingId = ref(null)
  const pendingActionLoadingId = ref(null)
  const onlyMentionMode = ref(false)
  const groupSendQueue = ref([])
  const groupQueueProcessing = ref(false)
  const groupLocalVersion = ref(0)

  const sessionActivity = ref({
    group: 0,
    private_admin_001: 0,
    private_user_001: 0
  })
  const sessionLatestIds = ref({
    group: null,
    private_admin_001: null,
    private_user_001: null
  })
  const activityTick = ref(1)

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
    return currentUser.value === 'admin'
  })

  const canUploadCurrentSession = computed(() => currentSession.value === 'private' && currentUser.value === 'admin')

  const pendingForAdmin = computed(() => pending.value.filter((item) => item.status === 'pending'))

  const groupQueueSize = computed(() => groupSendQueue.value.length + (groupQueueProcessing.value ? 1 : 0))

  const currentInputSending = computed(() => {
    if (currentSession.value === 'group') {
      return false
    }
    return sending.value
  })

  const selectedPending = computed(() => {
    if (!selectedPendingId.value) {
      return null
    }
    return pending.value.find((item) => item.id === selectedPendingId.value) || null
  })

  const knowledgeUpdatedAtLabel = computed(() =>
    knowledgeUpdatedAt.value ? formatKnowledgeTime(knowledgeUpdatedAt.value) : ''
  )

  const sessionPermissionHint = computed(() => {
    if (currentSession.value === 'group') {
      if (groupQueueSize.value > 0) {
        return `可继续输入，小Q 正按发送顺序处理 ${groupQueueSize.value} 条消息。`
      }
      if (onlyMentionMode.value) {
        return '仅@小Q 已开启，未@小Q 的群消息不会触发小Q思考。'
      }
      return '群聊支持参赛者/主办方发言，小Q 会自动判断是否回复。'
    }
    if (currentUser.value === 'admin') {
      if (selectedPending.value) {
        return `正在回答「${selectedPending.value.username}」的问题：${selectedPending.value.question}`
      }
      return '主办方可在此私信小Q，支持文本补充和 CSV/XLSX 上传。'
    }
    return '参赛者在小Q私信页仅可查看通知，不能发送消息。'
  })

  const sessions = computed(() => {
    const privateUserId = activeUser.value.userId
    const privateSessionKey = `private_${privateUserId}`
    const list = [
      {
        id: 'group',
        title: '🏆 腾讯PCG AI大赛交流群',
        preview: sessionPreview(groupMessages.value),
        activity: sessionActivity.value.group || 0
      },
      {
        id: 'private',
        title: '🐧 小Q (private message)',
        preview: sessionPreview(privateMessages.value[privateUserId] || []),
        activity: sessionActivity.value[privateSessionKey] || 0
      }
    ]
    return list.sort((a, b) => b.activity - a.activity)
  })

  const canRetry = computed(() => Boolean(lastFailedAction.value))

  function clearError() {
    errorMessage.value = ''
    lastFailedAction.value = null
  }

  function setError(message, retryAction = null) {
    errorMessage.value = message
    lastFailedAction.value = retryAction
  }

  function bumpSessionActivity(sessionKey) {
    sessionActivity.value[sessionKey] = activityTick.value
    activityTick.value += 1
  }

  function applySnapshot(data) {
    const nextGroup = Array.isArray(data?.group_messages) ? data.group_messages : []
    const nextPrivate = normalizePrivateMessages(data?.private_messages)
    const nextPending = Array.isArray(data?.pending) ? data.pending : []

    const nextLatest = {
      group: latestMessage(nextGroup)?.id ?? null,
      private_admin_001: latestMessage(nextPrivate.admin_001)?.id ?? null,
      private_user_001: latestMessage(nextPrivate.user_001)?.id ?? null
    }

    if (nextLatest.group && nextLatest.group !== sessionLatestIds.value.group) {
      bumpSessionActivity('group')
    }
    if (
      nextLatest.private_admin_001 &&
      nextLatest.private_admin_001 !== sessionLatestIds.value.private_admin_001
    ) {
      bumpSessionActivity('private_admin_001')
    }
    if (
      nextLatest.private_user_001 &&
      nextLatest.private_user_001 !== sessionLatestIds.value.private_user_001
    ) {
      bumpSessionActivity('private_user_001')
    }

    sessionLatestIds.value = nextLatest
    groupMessages.value = nextGroup
    privateMessages.value = nextPrivate
    pending.value = nextPending
  }

  function applyKnowledgeSnapshot(data) {
    knowledgeContent.value = typeof data?.content === 'string' ? data.content : ''
    knowledgeUpdatedAt.value = typeof data?.updated_at === 'string' ? data.updated_at : null
    knowledgeVersion.value = Number.isInteger(data?.version) ? data.version : 0
  }

  async function syncSnapshotSilently() {
    try {
      const data = await fetchInitData()
      applySnapshot(data)
    } catch (_error) {
      // Keep optimistic UI if snapshot sync fails.
    }
  }

  async function syncKnowledgeBaseSilently() {
    knowledgeLoading.value = true
    try {
      const data = await fetchKnowledgeBase()
      applyKnowledgeSnapshot(data)
      knowledgeError.value = ''
    } catch (_error) {
      if (knowledgeItems.value.length === 0) {
        knowledgeError.value = '知识库加载失败，请稍后重试。'
      }
    } finally {
      knowledgeLoading.value = false
    }
  }

  function appendPrivateMessage(userId, message) {
    if (!Array.isArray(privateMessages.value[userId])) {
      privateMessages.value[userId] = []
    }
    privateMessages.value[userId].push(message)
    bumpSessionActivity(`private_${userId}`)
  }

  function replaceMessage(list, messageId, nextMessage) {
    const index = list.findIndex((item) => item.id === messageId)
    if (index >= 0) {
      list.splice(index, 1, nextMessage)
    }
  }

  function removeMessage(list, messageId) {
    const index = list.findIndex((item) => item.id === messageId)
    if (index >= 0) {
      list.splice(index, 1)
    }
  }

  async function initialize() {
    if (loading.value) {
      return
    }
    loading.value = true
    clearError()
    setDemoRole(currentUser.value)
    try {
      const data = await fetchInitData()
      applySnapshot(data)
      await syncKnowledgeBaseSilently()
      initialized.value = true
    } catch (_error) {
      initialized.value = false
      setError('初始化失败，请检查后端是否启动后重试。', { kind: 'init' })
    } finally {
      loading.value = false
    }
  }

  function switchUser(nextUser) {
    if (!USER_MAP[nextUser]) {
      return
    }
    currentUser.value = nextUser
    setDemoRole(nextUser)
    selectedPendingId.value = null
    clearError()
  }

  function openSession(sessionId) {
    currentSession.value = sessionId
    currentView.value = 'chat'
    clearError()
  }

  function setSessionHomeTab(nextTab) {
    if (nextTab !== 'sessions' && nextTab !== 'knowledge') {
      return
    }
    sessionHomeTab.value = nextTab
    if (nextTab === 'knowledge' && !knowledgeLoading.value) {
      void syncKnowledgeBaseSilently()
    }
    clearError()
  }

  function openPrivateSession() {
    currentSession.value = 'private'
    currentView.value = 'chat'
    clearError()
  }

  function answerPending(itemId) {
    if (currentUser.value !== 'admin') {
      return
    }
    selectedPendingId.value = itemId
    openPrivateSession()
  }

  async function ignorePending(itemId) {
    if (currentUser.value !== 'admin' || pendingActionLoadingId.value) {
      return
    }
    pendingActionLoadingId.value = itemId
    clearError()
    try {
      setDemoRole('admin')
      await ignorePendingQuestion(itemId)
      if (selectedPendingId.value === itemId) {
        selectedPendingId.value = null
      }
      await syncSnapshotSilently()
    } catch (error) {
      setError(buildErrorMessage(error, '忽略待确认问题失败。'))
    } finally {
      pendingActionLoadingId.value = null
    }
  }

  function backToSessions() {
    currentView.value = 'sessions'
    clearError()
  }

  function toggleOnlyMentionMode() {
    onlyMentionMode.value = !onlyMentionMode.value
  }

  function openKnowledgeEditor() {
    currentView.value = 'knowledge-editor'
    knowledgeSaveError.value = ''
  }

  function closeKnowledgeEditor() {
    currentView.value = currentSession.value ? 'chat' : 'sessions'
    knowledgeSaveError.value = ''
  }

  function returnToGroupTest() {
    currentSession.value = 'group'
    currentView.value = 'chat'
    knowledgeSaveError.value = ''
  }

  async function saveKnowledgeText(text) {
    if (knowledgeSaving.value) return
    knowledgeSaving.value = true
    knowledgeSaveError.value = ''
    knowledgeSaveSuccess.value = ''
    setDemoRole(currentUser.value)
    try {
      const data = await updateKnowledgeBase(text, knowledgeVersion.value)
      knowledgeContent.value = typeof data?.content === 'string' ? data.content : text
      applyKnowledgeSnapshot(data)
      knowledgeSaveSuccess.value = `已保存于 ${formatKnowledgeTime(knowledgeUpdatedAt.value)}`
    } catch (_error) {
      knowledgeSaveError.value = '保存失败，请稍后重试。'
    } finally {
      knowledgeSaving.value = false
    }
  }

  function enqueueGroupSend(action) {
    const sender = USER_MAP[action.userKey] || USER_MAP.user
    const userDraftId = createLocalId('local_group_user')
    const shouldShowThinking = !action.onlyMentionMode || messageMentionsXiaoq(action.content)
    const thinkingId = shouldShowThinking ? createLocalId('local_group_thinking') : null
    const optimisticUserMessage = {
      id: userDraftId,
      user_id: sender.userId,
      username: sender.username,
      avatar: sender.userId === 'admin_001' ? 'admin' : 'user',
      content: action.content,
      timestamp: hhmmNow(),
      type: 'text'
    }

    groupMessages.value.push(optimisticUserMessage)
    bumpSessionActivity('group')

    if (thinkingId) {
      const thinkingMessage = createThinkingMessage(thinkingId)
      groupMessages.value.push(thinkingMessage)
      bumpSessionActivity('group')
    }

    groupSendQueue.value.push({
      ...action,
      userDraftId,
      thinkingId
    })
    groupLocalVersion.value += 1
    void drainGroupSendQueue()
  }

  async function drainGroupSendQueue() {
    if (groupQueueProcessing.value) {
      return
    }
    groupQueueProcessing.value = true

    try {
      while (groupSendQueue.value.length > 0) {
        const queuedAction = groupSendQueue.value.shift()
        if (queuedAction) {
          await executeQueuedGroupSend(queuedAction, true)
        }
      }
      await syncSnapshotAfterGroupQueue(groupLocalVersion.value)
    } finally {
      groupQueueProcessing.value = false
      if (groupSendQueue.value.length > 0) {
        void drainGroupSendQueue()
      }
    }
  }

  async function syncSnapshotAfterGroupQueue(versionBeforeSync) {
    try {
      const data = await fetchInitData()
      if (versionBeforeSync === groupLocalVersion.value && groupSendQueue.value.length === 0) {
        applySnapshot(data)
      }
    } catch (_error) {
      // Keep optimistic group messages if final snapshot sync fails.
    }
  }

  async function executeQueuedGroupSend(action, withRetry = true) {
    const sender = USER_MAP[action.userKey] || USER_MAP.user
    try {
      setDemoRole(action.userKey)
      const result = await sendGroupMessage({
        user_id: sender.userId,
        username: sender.username,
        content: action.content,
        only_mention_mode: Boolean(action.onlyMentionMode)
      })

      if (result?.user_message) {
        replaceMessage(groupMessages.value, action.userDraftId, result.user_message)
      }
      if (result?.xiaoq_reply && action.thinkingId) {
        replaceMessage(groupMessages.value, action.thinkingId, result.xiaoq_reply)
      } else if (result?.xiaoq_reply) {
        groupMessages.value.push(result.xiaoq_reply)
        bumpSessionActivity('group')
      } else {
        removeMessage(groupMessages.value, action.thinkingId)
      }
      if (!lastFailedAction.value) {
        clearError()
      }
    } catch (error) {
      removeMessage(groupMessages.value, action.thinkingId)
      removeMessage(groupMessages.value, action.userDraftId)
      const retryAction = {
        kind: 'group',
        userKey: action.userKey,
        content: action.content,
        onlyMentionMode: action.onlyMentionMode
      }
      setError(buildErrorMessage(error, '群聊发送失败。'), withRetry ? retryAction : null)
    }
  }

  async function executeAdminPrivateSend(action, withRetry = true) {
    sending.value = true
    clearError()

    const adminThreadId = 'admin_001'
    const draftId = createLocalId('local_private_admin')
    const thinkingId = createLocalId('local_private_thinking')
    const visibleContent = action.content || `[上传文件] ${action.file?.name || 'untitled'}`

    appendPrivateMessage(adminThreadId, {
      id: draftId,
      user_id: 'admin_001',
      username: '主办方',
      avatar: 'admin',
      content: visibleContent,
      timestamp: hhmmNow(),
      type: 'text'
    })
    appendPrivateMessage(adminThreadId, createThinkingMessage(thinkingId))

    try {
      setDemoRole('admin')
      const result = await sendAdminPrivateMessage({
        content: action.content,
        file: action.file,
        pendingId: action.pendingId || null
      })

      const xiaoqReply = {
        id: createLocalId('local_private_reply'),
        username: '小Q',
        avatar: 'xiaoq',
        content: result?.xiaoq_reply?.content || '收到～',
        timestamp: result?.xiaoq_reply?.timestamp || hhmmNow(),
        type: 'xiaoq'
      }
      replaceMessage(privateMessages.value[adminThreadId], thinkingId, xiaoqReply)

      if (result?.group_notification) {
        groupMessages.value.push(result.group_notification)
        bumpSessionActivity('group')
      }

      await Promise.all([syncSnapshotSilently(), syncKnowledgeBaseSilently()])
      if (action.pendingId) {
        selectedPendingId.value = null
      }
      clearError()
    } catch (error) {
      removeMessage(privateMessages.value[adminThreadId], thinkingId)
      removeMessage(privateMessages.value[adminThreadId], draftId)
      setError(buildErrorMessage(error, '私信发送失败。'), withRetry ? action : null)
    } finally {
      sending.value = false
    }
  }

  async function sendCurrentMessage(payload) {
    const normalized = normalizeSendPayload(payload)
    const content = normalized.text
    const file = normalized.file

    if (currentSession.value === 'group') {
      if (!content) {
        return
      }
      clearError()
      enqueueGroupSend({
        kind: 'group',
        userKey: currentUser.value,
        content,
        onlyMentionMode: onlyMentionMode.value
      })
      return
    }

    if (sending.value) {
      return
    }

    if (currentUser.value !== 'admin') {
      setError('参赛者在小Q私信页仅可查看消息，不能发送。')
      return
    }

    if (!content && !file) {
      return
    }

    await executeAdminPrivateSend(
      {
        kind: 'admin_private',
        content,
        file,
        pendingId: selectedPending.value?.id || null
      },
      true
    )
  }

  async function retryLastAction() {
    const action = lastFailedAction.value
    if (!action || sending.value) {
      return
    }
    if (action.kind === 'init') {
      await initialize()
      return
    }
    if (action.kind === 'group') {
      clearError()
      enqueueGroupSend(action)
      return
    }
    if (action.kind === 'admin_private') {
      await executeAdminPrivateSend(action, true)
    }
  }

  return {
    initialized,
    loading,
    sending,
    currentInputSending,
    errorMessage,
    currentUser,
    currentView,
    currentSession,
    groupMessages,
    privateMessages,
    pending,
    pendingActionLoadingId,
    groupQueueSize,
    onlyMentionMode,
    knowledgeItems,
    knowledgeLoading,
    knowledgeError,
    knowledgeContent,
    knowledgeUpdatedAt,
    knowledgeUpdatedAtLabel,
    knowledgeVersion,
    knowledgeSaving,
    knowledgeSaveError,
    knowledgeSaveSuccess,
    sessionHomeTab,
    activeUser,
    currentConversationName,
    currentMessages,
    canSendCurrentSession,
    canUploadCurrentSession,
    pendingForAdmin,
    selectedPending,
    sessionPermissionHint,
    sessions,
    canRetry,
    initialize,
    switchUser,
    openSession,
    openPrivateSession,
    answerPending,
    ignorePending,
    setSessionHomeTab,
    backToSessions,
    toggleOnlyMentionMode,
    openKnowledgeEditor,
    closeKnowledgeEditor,
    returnToGroupTest,
    saveKnowledgeText,
    sendCurrentMessage,
    retryLastAction
  }
})

function formatKnowledgeTime(value) {
  if (!value) {
    return hhmmNow()
  }
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) {
    return value.slice(11, 16) || hhmmNow()
  }
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`
}
