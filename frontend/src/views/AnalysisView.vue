<template>
  <div class="container-fluid p-0 analysis-layout">
    <div class="row g-0 min-vh-100">
      <aside class="col-12 col-lg-2 analysis-sidebar p-3 d-flex flex-column justify-content-between">
        <div>
          <RouterLink class="sidebar-brand mb-4" to="/dashboard">
            <i class="bi bi-bar-chart-line-fill text-info" aria-hidden="true"></i>
            <span>IPO Agent</span>
          </RouterLink>
          <nav class="nav flex-column gap-1" aria-label="Report navigation">
            <RouterLink to="/dashboard" class="nav-link text-white-50">
              <i class="bi bi-arrow-left me-2" aria-hidden="true"></i>Back to Dashboard
            </RouterLink>
            <a class="nav-link text-white bg-primary rounded" href="#top">
              <i class="bi bi-file-bar-graph me-2" aria-hidden="true"></i>Active Report
            </a>
            <a class="nav-link text-white-50" href="#risks">
              <i class="bi bi-shield-exclamation me-2" aria-hidden="true"></i>Risk Explorer
            </a>
            <a class="nav-link text-white-50" href="#audit-trace">
              <i class="bi bi-terminal me-2" aria-hidden="true"></i>Audit Trace
            </a>
          </nav>
        </div>
        <div class="border-top border-secondary pt-3 small text-white-50">
          Rubric {{ report?.audit_trace?.rubric_version || 'v2.1' }} · Blind Mode
        </div>
      </aside>

      <main id="top" class="col-12 col-lg-10 analysis-workspace p-3 p-md-4">
        <div v-if="loading" class="text-center py-5" role="status">
          <div class="spinner-border text-primary" aria-hidden="true"></div>
          <div class="text-muted small mt-2">Loading analysis report…</div>
        </div>

        <div v-else-if="error" class="alert alert-danger" role="alert">{{ error }}</div>

        <template v-else-if="report && offer && book && scan">
          <div class="d-flex flex-wrap justify-content-between align-items-center gap-3 mb-3">
            <div>
              <div class="d-flex flex-wrap align-items-center gap-2">
                <h1 class="h4 fw-bold mb-0">{{ offer.company_name }}</h1>
                <span class="badge bg-dark">{{ offer.segment }}</span>
                <span class="badge bg-info-subtle text-dark">Strict Pre-IPO Blind Mode</span>
              </div>
              <div class="text-muted small mt-1">
                CIN: {{ offer.cin }} · Price Band: ₹{{ offer.price_floor }} – ₹{{ offer.price_cap }}
                · Lot: {{ offer.lot_size }} shares
              </div>
            </div>

            <div class="d-flex flex-wrap gap-2">
              <button
                class="btn btn-outline-success btn-sm fw-semibold"
                type="button"
                :disabled="Boolean(exportBusy)"
                @click="runExport('XLSX')"
              >
                <i class="bi bi-file-earmark-spreadsheet me-1" aria-hidden="true"></i>
                {{ exportBusy === 'XLSX' ? 'Building Excel…' : 'Excel model' }}
              </button>
              <button
                class="btn btn-outline-primary btn-sm fw-semibold"
                type="button"
                :disabled="Boolean(exportBusy)"
                @click="runExport('POWERBI_KIT')"
              >
                <i class="bi bi-file-zip me-1" aria-hidden="true"></i>
                {{ exportBusy === 'POWERBI_KIT' ? 'Building kit…' : 'Power BI kit' }}
              </button>
              <button
                class="btn btn-outline-dark btn-sm fw-semibold"
                type="button"
                :disabled="Boolean(exportBusy)"
                @click="showPowerBi = true"
              >
                <i class="bi bi-bar-chart-line me-1" aria-hidden="true"></i>
                Power BI publish
              </button>
              <button
                class="btn btn-dark btn-sm fw-semibold"
                type="button"
                :disabled="Boolean(exportBusy)"
                @click="runExport('TXT_AUDIT')"
              >
                <i class="bi bi-file-earmark-text me-1" aria-hidden="true"></i>
                {{ exportBusy === 'TXT_AUDIT' ? 'Building audit…' : 'Audit .txt' }}
              </button>
            </div>
          </div>
          <div v-if="downloadError" class="alert alert-danger py-2 small" role="alert">
            {{ downloadError }}
          </div>

          <div class="card border-0 shadow-sm mb-4">
            <div
              class="card-body py-2 px-3 d-flex flex-wrap align-items-center justify-content-between gap-3"
            >
              <div class="small fw-semibold">
                <i class="bi bi-sliders text-primary me-2" aria-hidden="true"></i>
                What-If Price Simulator:
                <span class="badge bg-primary ms-1">₹{{ simPrice }}</span>
              </div>
              <div class="d-flex align-items-center gap-2 flex-grow-1 analysis-slider">
                <span class="small text-muted">₹{{ offer.price_floor }}</span>
                <input
                  v-model.number="simPrice"
                  type="range"
                  class="form-range mb-0"
                  :min="offer.price_floor"
                  :max="offer.price_cap"
                  step="1"
                  :aria-label="`Simulated IPO price, currently ₹${simPrice}`"
                />
                <span class="small text-muted">₹{{ offer.price_cap }}</span>
              </div>
              <div class="small text-muted">
                Min Ticket:
                <strong>₹{{ minTicketAtSim.toLocaleString('en-IN') }}</strong>
              </div>
            </div>
          </div>

          <KpiStrip :book="book" :metrics="liveMetrics" />

          <div class="row g-3 mb-4">
            <div class="col-lg-7">
              <ProFormaChart
                :book="book"
                :financials="report.extracted.financials"
                :post-equity-cr="liveMetrics.postEquityCr"
              />
            </div>
            <div class="col-lg-5">
              <SebiChecklist :guardrails="report.sebi_guardrails" />
            </div>
          </div>

          <div class="row g-3 mb-4">
            <div class="col-lg-5">
              <PeerValuationChart
                :company-name="offer.company_name"
                :normalized-pe="liveMetrics.normalizedPe"
                :post-pb="liveMetrics.postPb"
                :peers="report.extracted.peers"
              />
            </div>
            <div class="col-lg-7">
              <VerdictCard :verdict="report.verdict" />
            </div>
          </div>

          <section id="risks" class="card border-0 shadow-sm mb-4">
            <div class="card-body">
              <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
                <h2 class="h6 fw-bold mb-0">
                  <i class="bi bi-search text-primary me-2" aria-hidden="true"></i>
                  Company Deep-Dive & Risk Explorer
                </h2>
                <div class="btn-group btn-group-sm" role="group" aria-label="Filter risk categories">
                  <button
                    v-for="tab in riskTabs"
                    :key="tab"
                    class="btn"
                    :class="riskFilter === tab ? 'btn-dark' : 'btn-outline-secondary'"
                    type="button"
                    @click="riskFilter = tab"
                  >
                    {{ tab }}
                  </button>
                </div>
              </div>

              <div class="row g-3 small">
                <div
                  v-if="riskFilter === 'ALL' || riskFilter === 'OPERATIONAL'"
                  class="col-md-4"
                >
                  <div class="p-3 rounded border bg-light h-100">
                    <div class="fw-bold mb-1">Business & Operations</div>
                    <p class="mb-2">{{ scan.business_model_summary }}</p>
                    <div class="text-muted">
                      <strong>Utilization:</strong> {{ scan.capacity_utilization_summary }}
                    </div>
                    <div class="text-muted">
                      <strong>Top-10 Customers:</strong> {{ scan.top_10_customers_pct }}% ·
                      <strong>Suppliers:</strong> {{ scan.top_10_suppliers_pct }}%
                    </div>
                  </div>
                </div>
                <div
                  v-if="riskFilter === 'ALL' || riskFilter === 'SANCTIONS'"
                  class="col-md-4"
                >
                  <div class="p-3 rounded border bg-light h-100">
                    <div class="fw-bold mb-1 text-warning-emphasis">Sanctions, Tariffs & Forex</div>
                    <ul class="ps-3 mb-0">
                      <li
                        v-for="(item, index) in scan.sanctions_and_tariff_risks"
                        :key="index"
                      >
                        {{ item }}
                      </li>
                      <li
                        v-if="!scan.sanctions_and_tariff_risks.length"
                        class="text-muted"
                      >
                        No major cross-border risks flagged.
                      </li>
                    </ul>
                  </div>
                </div>
                <div
                  v-if="riskFilter === 'ALL' || riskFilter === 'GOVERNANCE'"
                  class="col-md-4"
                >
                  <div class="p-3 rounded border bg-light h-100">
                    <div class="fw-bold mb-1 text-danger">Governance & Compliance</div>
                    <ul class="ps-3 mb-0">
                      <li
                        v-for="(item, index) in scan.regulatory_and_governance_flags"
                        :key="index"
                      >
                        {{ item }}
                      </li>
                      <li
                        v-if="!scan.regulatory_and_governance_flags.length"
                        class="text-muted"
                      >
                        No severe compliance flags found.
                      </li>
                    </ul>
                  </div>
                </div>
              </div>
            </div>
          </section>

          <section id="audit-trace" class="card border-0 shadow-sm">
            <div class="card-body">
              <button
                class="btn btn-link text-decoration-none p-0 fw-bold text-dark d-flex align-items-center gap-2"
                type="button"
                :aria-expanded="showAudit"
                @click="showAudit = !showAudit"
              >
                <i
                  :class="showAudit ? 'bi bi-chevron-down' : 'bi bi-chevron-right'"
                  aria-hidden="true"
                ></i>
                Audit Trace, Formula Derivations & RHP Page Citations
              </button>

              <div v-if="showAudit" class="mt-3 row g-3 small">
                <div class="col-md-7">
                  <div class="fw-bold mb-2">Formula Derivations</div>
                  <pre class="bg-dark text-light p-3 rounded mb-0 analysis-audit-json">{{
                    JSON.stringify(report.audit_trace.formula_derivations, null, 2)
                  }}</pre>
                </div>
                <div class="col-md-5">
                  <div class="p-3 rounded border bg-light h-100">
                    <div class="fw-bold mb-2">RHP Page Citations</div>
                    <div
                      v-for="(page, section) in report.audit_trace.page_citations"
                      :key="section"
                    >
                      <span class="text-muted">{{ section }}:</span>
                      <strong>Page {{ page }}</strong>
                    </div>
                    <p
                      v-if="!Object.keys(report.audit_trace.page_citations).length"
                      class="text-muted mb-0"
                    >
                      No page citations were returned.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </section>
        </template>
        <PowerBIModal
          :visible="showPowerBi"
          :analysis-id="route.params.id"
          :company-name="offer?.company_name || 'IPO report'"
          @close="showPowerBi = false"
          @fallback="runExport('POWERBI_KIT')"
        />
      </main>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { useAnalysisStore } from '../stores/analysisStore'
import KpiStrip from '../components/KpiStrip.vue'
import ProFormaChart from '../components/ProFormaChart.vue'
import SebiChecklist from '../components/SebiChecklist.vue'
import PeerValuationChart from '../components/PeerValuationChart.vue'
import VerdictCard from '../components/VerdictCard.vue'
import PowerBIModal from '../components/PowerBIModal.vue'

const route = useRoute()
const store = useAnalysisStore()

const loading = ref(true)
const error = ref('')
const downloadError = ref('')
const exportBusy = ref('')
const showPowerBi = ref(false)
const simPrice = ref(0)
const riskFilter = ref('ALL')
const showAudit = ref(false)
const riskTabs = ['ALL', 'OPERATIONAL', 'SANCTIONS', 'GOVERNANCE']
let reportRequestGeneration = 0

const report = computed(() => store.selectedAnalysis?.report || null)
const offer = computed(() => report.value?.extracted?.offer || null)
const book = computed(() => report.value?.book_methods || null)
const scan = computed(() => report.value?.company_scan || null)

watch(
  () => route.params.id,
  (id) => {
    void loadReport(id)
  },
  { immediate: true },
)

async function loadReport(id) {
  const requestGeneration = ++reportRequestGeneration
  loading.value = true
  error.value = ''
  downloadError.value = ''
  store.selectedAnalysis = null
  try {
    const data = await store.fetchFullReport(id)
    if (requestGeneration !== reportRequestGeneration) return
    if (!data.report?.extracted?.offer || !data.report?.book_methods) {
      throw new Error('The saved analysis report is incomplete.')
    }
    simPrice.value = data.report.extracted.offer.price_cap
  } catch (requestError) {
    if (requestGeneration !== reportRequestGeneration) return
    error.value =
      requestError.response?.data?.error ||
      requestError.message ||
      'Could not load IPO analysis report.'
  } finally {
    if (requestGeneration === reportRequestGeneration) loading.value = false
  }
}

const liveMetrics = computed(() => {
  if (!offer.value || !book.value) return {}

  const price = simPrice.value || offer.value.price_cap
  const postMcap = round2((book.value.post_issue_shares * price) / 1e7)
  const freshIssueCr = (offer.value.fresh_issue_shares * price) / 1e7
  const issueExpenseRate = offer.value.segment === 'SME' ? 0.09 : 0.07
  const estimatedExpenses = freshIssueCr * issueExpenseRate
  const postEquityCr = round2(
    book.value.pre_ipo_net_worth_cr + Math.max(0, freshIssueCr - estimatedExpenses),
  )
  const postDe = ratio(book.value.post_ipo_debt_cr, postEquityCr)
  const headlinePe = ratio(postMcap, book.value.latest_fy_pat_cr)
  const normalizedPe = ratio(postMcap, book.value.normalized_fy_pat_cr)
  const postPb = ratio(postMcap, postEquityCr)
  const peerAveragePe = book.value.peer_avg_pe
  const impliedDiscount =
    peerAveragePe && normalizedPe !== null
      ? round1(((peerAveragePe - normalizedPe) / peerAveragePe) * 100)
      : null

  return {
    postMcap,
    postEquityCr,
    postDe,
    headlinePe,
    normalizedPe,
    postPb,
    impliedDiscount,
  }
})

const minTicketAtSim = computed(() => {
  if (!offer.value) return 0
  const lots = offer.value.segment === 'SME' ? 2 : 1
  return Math.round(offer.value.lot_size * simPrice.value * lots)
})

async function runExport(artifactType) {
  if (!offer.value) return
  downloadError.value = ''
  if (artifactType === 'POWERBI_KIT') showPowerBi.value = false
  exportBusy.value = artifactType
  const companySlug =
    offer.value.company_name
      .replace(/[^A-Za-z0-9]+/g, '_')
      .replace(/^_+|_+$/g, '') || 'IPO'
  try {
    await store.exportAndDownload(route.params.id, artifactType, companySlug)
  } catch (requestError) {
    downloadError.value =
      requestError.response?.data?.error ||
      requestError.message ||
      'Could not create the requested report export.'
  } finally {
    exportBusy.value = ''
  }
}

function ratio(numerator, denominator) {
  return denominator > 0 ? round2(numerator / denominator) : null
}

function round2(value) {
  return Number(value.toFixed(2))
}

function round1(value) {
  return Number(value.toFixed(1))
}
</script>
