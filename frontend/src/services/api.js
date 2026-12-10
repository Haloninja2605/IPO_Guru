import axios from 'axios'

const api = axios.create({ baseURL: '/api' })
let refreshInFlight

api.interceptors.request.use((config) => {
  const accessToken = localStorage.getItem('ipo-guru-access')
  if (accessToken) config.headers.Authorization = `Bearer ${accessToken}`
  return config
})

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config
    const isAuthRequest = ['/auth/login', '/auth/register', '/auth/refresh'].some((path) =>
      original?.url?.startsWith(path),
    )
    if (error.response?.status !== 401 || !original || original._retried || isAuthRequest) {
      return Promise.reject(error)
    }

    const refreshToken = localStorage.getItem('ipo-guru-refresh')
    if (!refreshToken) {
      clearSession()
      window.dispatchEvent(new Event('ipo-guru:unauthorized'))
      return Promise.reject(error)
    }

    original._retried = true
    try {
      refreshInFlight ||= axios
        .post('/api/auth/refresh', null, {
          headers: { Authorization: `Bearer ${refreshToken}` },
        })
        .then(({ data }) => {
          localStorage.setItem('ipo-guru-access', data.access_token)
          return data.access_token
        })
        .finally(() => {
          refreshInFlight = undefined
        })
      const accessToken = await refreshInFlight
      original.headers.Authorization = `Bearer ${accessToken}`
      return api(original)
    } catch (refreshError) {
      clearSession()
      window.dispatchEvent(new Event('ipo-guru:unauthorized'))
      return Promise.reject(refreshError)
    }
  },
)

export function persistSession({ access_token, refresh_token, user }) {
  localStorage.setItem('ipo-guru-access', access_token)
  localStorage.setItem('ipo-guru-refresh', refresh_token)
  localStorage.setItem('ipo-guru-user', JSON.stringify(user))
}

export function clearSession() {
  localStorage.removeItem('ipo-guru-access')
  localStorage.removeItem('ipo-guru-refresh')
  localStorage.removeItem('ipo-guru-user')
}

export default api
