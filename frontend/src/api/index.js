import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 60000
})

export function setDemoRole(role) {
  api.defaults.headers.common['X-Demo-Role'] = role === 'admin' ? 'admin' : 'user'
}

export async function fetchInitData() {
  const { data } = await api.get('/api/init')
  return data
}

export async function sendGroupMessage(payload) {
  const { data } = await api.post('/api/chat/group', payload, { timeout: 120000 })
  return data
}

export async function sendAdminPrivateMessage({ content = '', file = null, pendingId = null }) {
  if (file) {
    const formData = new FormData()
    if (content) {
      formData.append('content', content)
    }
    if (pendingId) {
      formData.append('pending_id', pendingId)
    }
    formData.append('file', file)
    const { data } = await api.post('/api/chat/private/admin', formData, {
      timeout: 120000,
      headers: { 'Content-Type': 'multipart/form-data' }
    })
    return data
  }

  const { data } = await api.post(
    '/api/chat/private/admin',
    { content, pending_id: pendingId },
    {
      timeout: 120000
    }
  )
  return data
}

export async function fetchPending() {
  const { data } = await api.get('/api/pending')
  return data
}

export async function ignorePendingQuestion(pendingId) {
  const { data } = await api.post(`/api/pending/${pendingId}/ignore`)
  return data
}

export async function fetchKnowledgeBase() {
  const { data } = await api.get('/api/knowledge')
  return data
}

export async function updateKnowledgeBase(content, version = null) {
  const { data } = await api.put('/api/knowledge', { content, version })
  return data
}

setDemoRole('user')
