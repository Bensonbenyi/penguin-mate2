import axios from 'axios'

const api = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000',
  timeout: 60000
})

export async function fetchInitData() {
  const { data } = await api.get('/api/init')
  return data
}

export async function sendGroupMessage(payload) {
  const { data } = await api.post('/api/chat/group', payload, { timeout: 120000 })
  return data
}

export async function fetchPending() {
  const { data } = await api.get('/api/pending')
  return data
}
