import { defineStore } from 'pinia'
import { ref } from 'vue'
import api from '../services/api'

export const useAnalysisStore = defineStore('analysis', () => {
  const history = ref([])
  const activeTask = ref(null)
  const selectedAnalysis = ref(null)
  const historyError = ref('')
  const pollingError = ref('')
  let pollTimer = null
  let pollGeneration = 0
  let reportRequestGeneration = 0

  async function fetchHistory() {
    try {
      const { data } = await api.get('/rhp/history')
      history.value = data.items
      historyError.value = ''
      return data.items
    } catch (error) {
      historyError.value =
        error.response?.data?.error || 'Could not load analysis history.'
      throw error
    }
  }

  async function refreshHistory() {
    try {
      await fetchHistory()
    } catch {
      // The visible historyError keeps the failure available to the dashboard.
    }
  }

  function stopPolling() {
    pollGeneration += 1
    if (pollTimer !== null) {
      clearTimeout(pollTimer)
      pollTimer = null
    }
  }

  function updateHistoryStatus(analysisId, state) {
    const item = history.value.find((entry) => entry.id === analysisId)
    if (!item) return
    if (state === 'SUCCESS') item.status = 'COMPLETED'
    else if (state === 'FAILURE' || state === 'REVOKED') item.status = 'FAILED'
    else if (state !== 'PENDING') item.status = 'PROCESSING'
  }

  function startPolling(taskId) {
    stopPolling()
    pollingError.value = ''
    const generation = pollGeneration

    async function poll() {
      if (generation !== pollGeneration) return
      try {
        const { data } = await api.get(`/tasks/${taskId}`)
        if (generation !== pollGeneration) return

        activeTask.value = { ...activeTask.value, ...data }
        updateHistoryStatus(data.analysis_id, data.state)

        if (['SUCCESS', 'FAILURE', 'REVOKED'].includes(data.state)) {
          pollTimer = null
          await refreshHistory()
          return
        }
        pollingError.value = ''
        pollTimer = setTimeout(poll, 1500)
      } catch (error) {
        if (generation !== pollGeneration) return
        pollingError.value =
          error.response?.data?.error || 'Could not check analysis progress; retrying.'
        if (error.response?.status !== 401) {
          pollTimer = setTimeout(poll, 3000)
        }
      }
    }

    void poll()
  }

  async function uploadRhp(formData) {
    const { data } = await api.post('/rhp/upload', formData)
    activeTask.value = {
      taskId: data.task_id,
      analysisId: data.analysis_id,
      state: 'PENDING',
      step_number: 0,
      progress: 5,
      message: 'Uploaded. Waiting for the analysis worker...',
    }
    pollingError.value = ''
    startPolling(data.task_id)
    await refreshHistory()
    return data
  }

  async function fetchAnalysisDetail(id) {
    const { data } = await api.get(`/rhp/${id}`)
    selectedAnalysis.value = data
    return data
  }

  async function fetchFullReport(id) {
    const requestGeneration = ++reportRequestGeneration
    const { data } = await api.get(`/analysis/${id}`)
    if (requestGeneration === reportRequestGeneration) {
      selectedAnalysis.value = data
    }
    return data
  }

  async function downloadAudit(id) {
    const { data } = await api.get(`/rhp/${id}/audit`, {
      responseType: 'blob',
    })
    const url = URL.createObjectURL(data)
    const link = document.createElement('a')
    link.href = url
    link.download = `ipo-analysis-${id}-audit.txt`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 0)
  }

  async function downloadTxtAudit(id, companySlug = 'IPO') {
    const { data } = await api.get(`/analysis/${id}/audit-txt`, {
      responseType: 'blob',
    })
    const url = window.URL.createObjectURL(
      new Blob([data], { type: 'text/plain' }),
    )
    const link = document.createElement('a')
    link.href = url
    link.download = `${companySlug}_IPO_Audit.txt`
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => window.URL.revokeObjectURL(url), 0)
  }

  async function exportAndDownload(id, artifactType, companySlug = 'IPO') {
    const endpoints = {
      XLSX: 'excel',
      POWERBI_KIT: 'powerbi-kit',
      TXT_AUDIT: 'txt',
    }
    const endpoint = endpoints[artifactType]
    if (!endpoint) throw new Error('Unsupported report export type.')

    const { data: task } = await api.post(`/reports/${id}/${endpoint}`)
    for (let attempt = 0; attempt < 100; attempt += 1) {
      const { data: status } = await api.get(
        `/reports/tasks/${task.task_id}`,
        { params: { analysis_id: id } },
      )
      if (status.state === 'SUCCESS') {
        const { data: file } = await api.get(
          `/reports/${id}/artifacts/${status.artifact_id}`,
          { responseType: 'blob' },
        )
        const url = window.URL.createObjectURL(file)
        const link = document.createElement('a')
        link.href = url
        const extension =
          artifactType === 'XLSX'
            ? 'xlsx'
            : artifactType === 'POWERBI_KIT'
              ? 'zip'
              : 'txt'
        link.download = `${companySlug}.${extension}`
        document.body.appendChild(link)
        link.click()
        link.remove()
        window.setTimeout(() => window.URL.revokeObjectURL(url), 0)
        return status
      }
      if (status.state === 'FAILURE') {
        throw new Error(status.error || 'The report export failed.')
      }
      await new Promise((resolve) => window.setTimeout(resolve, 1200))
    }
    throw new Error('The report export is taking longer than expected.')
  }

  async function fetchPowerBIStatus() {
    const { data } = await api.get('/reports/powerbi/status')
    return data
  }

  async function pushReportToPowerBI(id) {
    const { data } = await api.post(`/reports/${id}/powerbi-push`)
    return data
  }

  return {
    history,
    activeTask,
    selectedAnalysis,
    historyError,
    pollingError,
    fetchHistory,
    refreshHistory,
    startPolling,
    stopPolling,
    uploadRhp,
    fetchAnalysisDetail,
    fetchFullReport,
    downloadAudit,
    downloadTxtAudit,
    exportAndDownload,
    fetchPowerBIStatus,
    pushReportToPowerBI,
  }
})
