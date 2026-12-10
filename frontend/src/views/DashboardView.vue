<script setup>
import { onMounted, onUnmounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { useTheme } from '../composables/useTheme'
import AgentProgressTracker from '../components/AgentProgressTracker.vue'
import UploadDropzone from '../components/UploadDropzone.vue'
import { useAnalysisStore } from '../stores/analysisStore'
import { useAuthStore } from '../stores/authStore'

const auth = useAuthStore()
const analysisStore = useAnalysisStore()
const router = useRouter()
const theme = useTheme()
const detailError = ref('')

onMounted(() => analysisStore.refreshHistory())
onUnmounted(() => analysisStore.stopPolling())

async function signOut() {
  analysisStore.stopPolling()
  try {
    await auth.logout()
    await router.push('/login')
  } catch {
    await router.push({ path: '/login', query: { logout_error: '1' } })
  }
}

async function inspectParsed(id) {
  detailError.value = ''
  try {
    await analysisStore.fetchAnalysisDetail(id)
  } catch (error) {
    detailError.value =
      error.response?.data?.error || 'Could not load parsed RHP details.'
  }
}

async function downloadAudit() {
  const analysisId = analysisStore.selectedAnalysis?.summary.id
  if (!analysisId) return
  detailError.value = ''
  try {
    await analysisStore.downloadAudit(analysisId)
  } catch (error) {
    detailError.value =
      error.response?.data?.error || 'Could not download the audit report.'
  }
}
</script>

<template>
  <div class="container-fluid p-0 dashboard-layout">
    <div class="row g-0 min-vh-100">
      <aside class="col-12 col-lg-2 dashboard-sidebar d-flex flex-column">
        <div>
          <RouterLink class="sidebar-brand" to="/dashboard">
            <i class="bi bi-bar-chart-line-fill text-info" aria-hidden="true"></i>
            <span>IPO Agent</span>
          </RouterLink>
          <nav class="nav flex-column gap-1 mt-4" aria-label="Main navigation">
            <button class="nav-link active text-start" type="button" aria-current="page">
              <i class="bi bi-speedometer2 me-2" aria-hidden="true"></i>Dashboard
            </button>
            <button class="nav-link" type="button" disabled>
              <i class="bi bi-cloud-upload me-2" aria-hidden="true"></i>Upload RHP
            </button>
            <button class="nav-link" type="button" disabled>
              <i class="bi bi-graph-up me-2" aria-hidden="true"></i>Financials
            </button>
            <button class="nav-link" type="button" disabled>
              <i class="bi bi-people me-2" aria-hidden="true"></i>Peers
            </button>
            <button class="nav-link" type="button" disabled>
              <i class="bi bi-shield-check me-2" aria-hidden="true"></i>SEBI Rules
            </button>
            <button class="nav-link" type="button" disabled>
              <i class="bi bi-file-earmark-text me-2" aria-hidden="true"></i>Reports
            </button>
          </nav>
        </div>
        <div class="sidebar-account mt-4">
          <p class="small text-white-50 text-truncate mb-2">{{ auth.user?.full_name }}</p>
          <button class="btn btn-outline-light btn-sm w-100" type="button" @click="signOut">
            <i class="bi bi-box-arrow-right me-1" aria-hidden="true"></i>Sign out
          </button>
        </div>
      </aside>

      <main class="col-12 col-lg-10 dashboard-workspace">
        <header class="workspace-header d-flex flex-wrap justify-content-between align-items-center gap-3 mb-4">
          <div>
            <h1 class="h4 fw-bold mb-1">IPO Analysing Agent Dashboard</h1>
            <span class="badge rounded-pill text-bg-secondary">Milestone 3 · IPO analysis pipeline</span>
          </div>
          <div class="d-flex flex-wrap align-items-center gap-2">
            <button class="btn btn-outline-success btn-sm" type="button" disabled>
              <i class="bi bi-file-earmark-excel me-1" aria-hidden="true"></i>Export Excel
            </button>
            <button class="btn btn-outline-primary btn-sm" type="button" disabled>
              <i class="bi bi-bar-chart me-1" aria-hidden="true"></i>Power BI Report
            </button>
            <button class="btn btn-outline-secondary btn-sm" type="button" disabled>
              <i class="bi bi-file-earmark-text me-1" aria-hidden="true"></i>Download Audit .txt
            </button>
            <button
              class="btn btn-outline-secondary btn-sm"
              type="button"
              :aria-label="`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`"
              @click="theme = theme === 'light' ? 'dark' : 'light'"
            >
              <i :class="theme === 'light' ? 'bi bi-moon' : 'bi bi-sun'" aria-hidden="true"></i>
            </button>
          </div>
        </header>

        <UploadDropzone />
        <AgentProgressTracker />

        <section class="card border-0 shadow-sm">
          <div class="card-body p-3 p-md-4">
            <div class="d-flex justify-content-between align-items-center mb-3">
              <h2 class="h6 fw-bold mb-0">My analyzed IPOs</h2>
              <button
                class="btn btn-outline-secondary btn-sm"
                type="button"
                @click="analysisStore.refreshHistory()"
              >
                <i class="bi bi-arrow-clockwise me-1" aria-hidden="true"></i>Refresh
              </button>
            </div>

            <div
              v-if="analysisStore.historyError"
              class="alert alert-danger py-2 small"
              role="alert"
            >
              {{ analysisStore.historyError }}
            </div>

            <div class="table-responsive">
              <table class="table table-hover align-middle small mb-0">
                <thead class="table-light">
                  <tr>
                    <th scope="col">Company / file</th>
                    <th scope="col">Segment</th>
                    <th scope="col">Price band</th>
                    <th scope="col">Status</th>
                    <th scope="col">Short-term</th>
                    <th scope="col">Long-term</th>
                    <th scope="col">Details</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-if="!analysisStore.history.length">
                    <td colspan="7" class="text-center text-secondary py-4">
                      No RHPs uploaded yet. Upload a PDF above to start.
                    </td>
                  </tr>
                  <tr v-for="item in analysisStore.history" :key="item.id">
                    <td class="fw-semibold">{{ item.company_name }}</td>
                    <td>{{ item.segment }}</td>
                    <td>{{ item.price_band }}</td>
                    <td>
                      <span
                        class="badge"
                        :class="{
                          'text-bg-success': item.status === 'COMPLETED',
                          'text-bg-warning': ['PENDING', 'PROCESSING'].includes(item.status),
                          'text-bg-danger': item.status === 'FAILED',
                        }"
                      >
                        {{ item.status }}
                      </span>
                    </td>
                    <td>{{ item.short_term_verdict || '—' }}</td>
                    <td>{{ item.long_term_verdict || '—' }}</td>
                    <td>
                      <button
                        class="btn btn-outline-primary btn-sm"
                        type="button"
                        :disabled="item.status !== 'COMPLETED'"
                        @click="inspectParsed(item.id)"
                      >
                        Inspect parsed RHP
                      </button>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>

            <div v-if="detailError" class="alert alert-danger py-2 small mt-3" role="alert">
              {{ detailError }}
            </div>
            <section
              v-if="analysisStore.selectedAnalysis"
              class="alert alert-light border mt-3 mb-0 small"
              aria-label="RHP ingestion details"
            >
              <div class="d-flex justify-content-between align-items-center mb-2">
                <strong>
                  Parsed RHP summary:
                  {{ analysisStore.selectedAnalysis.summary.company_name }}
                </strong>
                <div class="d-flex gap-2">
                  <button
                    v-if="analysisStore.selectedAnalysis.audit_available"
                    class="btn btn-outline-primary btn-sm"
                    type="button"
                    @click="downloadAudit"
                  >
                    <i class="bi bi-download me-1" aria-hidden="true"></i>Download audit
                  </button>
                  <button
                    class="btn-close"
                    type="button"
                    aria-label="Close parsed RHP summary"
                    @click="analysisStore.selectedAnalysis = null"
                  ></button>
                </div>
              </div>
              <div
                v-if="analysisStore.selectedAnalysis.result_payload.verdict"
                class="row g-2 mb-3"
              >
                <div class="col-md-6">
                  <strong>Short-term:</strong>
                  {{ analysisStore.selectedAnalysis.result_payload.verdict.short_term_verdict }}
                </div>
                <div class="col-md-6">
                  <strong>Long-term:</strong>
                  {{ analysisStore.selectedAnalysis.result_payload.verdict.long_term_verdict }}
                </div>
                <p class="mb-1">
                  {{ analysisStore.selectedAnalysis.result_payload.verdict.short_term_rationale }}
                </p>
                <p class="mb-1">
                  {{ analysisStore.selectedAnalysis.result_payload.verdict.long_term_rationale }}
                </p>
              </div>
              <pre class="mb-0 bg-dark text-light p-3 rounded overflow-auto">{{
                JSON.stringify(analysisStore.selectedAnalysis.ingestion_summary, null, 2)
              }}</pre>
              <details
                v-if="analysisStore.selectedAnalysis.result_payload.verdict"
                class="mt-3"
              >
                <summary class="fw-semibold">Full structured analysis</summary>
                <pre class="mt-2 mb-0 bg-dark text-light p-3 rounded overflow-auto">{{
                  JSON.stringify(analysisStore.selectedAnalysis.result_payload, null, 2)
                }}</pre>
              </details>
            </section>
          </div>
        </section>
      </main>
    </div>
  </div>
</template>
