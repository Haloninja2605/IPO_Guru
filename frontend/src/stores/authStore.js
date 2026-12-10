import { computed, ref } from 'vue'
import { defineStore } from 'pinia'
import api, { clearSession, persistSession } from '../services/api'

export const useAuthStore = defineStore('auth', () => {
  const accessToken = ref(localStorage.getItem('ipo-guru-access'))
  const refreshToken = ref(localStorage.getItem('ipo-guru-refresh'))
  const user = ref(JSON.parse(localStorage.getItem('ipo-guru-user') || 'null'))
  const sessionChecked = ref(false)
  const isAuthenticated = computed(() => Boolean(accessToken.value && refreshToken.value))

  async function ensureSession() {
    if (sessionChecked.value) return isAuthenticated.value
    sessionChecked.value = true
    if (!isAuthenticated.value) return false

    try {
      const { data } = await api.get('/auth/me')
      user.value = data.user
      localStorage.setItem('ipo-guru-user', JSON.stringify(data.user))
      return true
    } catch (requestError) {
      if (requestError.response?.status !== 401) {
        sessionChecked.value = false
        throw requestError
      }
      clearLocalSession()
      return false
    }
  }

  function applySession(session) {
    accessToken.value = session.access_token
    refreshToken.value = session.refresh_token
    user.value = session.user
    sessionChecked.value = true
    persistSession(session)
  }

  async function login(credentials) {
    const { data } = await api.post('/auth/login', credentials)
    applySession(data)
  }

  async function register(details) {
    await api.post('/auth/register', details)
  }

  async function logout() {
    try {
      if (accessToken.value) {
        await api.post('/auth/logout', { refresh_token: refreshToken.value })
      }
    } finally {
      accessToken.value = null
      refreshToken.value = null
      user.value = null
      sessionChecked.value = true
      clearSession()
    }
  }

  function clearLocalSession() {
    accessToken.value = null
    refreshToken.value = null
    user.value = null
    sessionChecked.value = true
    clearSession()
  }

  window.addEventListener('ipo-guru:unauthorized', clearLocalSession)

  return {
    accessToken,
    refreshToken,
    user,
    isAuthenticated,
    ensureSession,
    login,
    register,
    logout,
  }
})
