<template>
  <div class="card border-0 shadow-sm h-100">
    <div class="card-body">
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div>
          <h2 class="h6 fw-bold mb-0">Peer Valuation Comparison (P/E Ratio)</h2>
          <div class="text-muted small">
            IPO Normalized P/E ({{ multiple(normalizedPe) }}x) vs. RHP Listed Peers
          </div>
        </div>
        <span class="badge bg-primary-subtle text-primary">Post-Issue P/B: {{ multiple(postPb) }}x</span>
      </div>

      <div v-if="hasCompanyPe && hasPeers" class="analysis-peer-chart">
        <Bar :data="peerChartData" :options="chartOptions" />
      </div>
      <div v-else class="alert alert-light border text-muted small mb-0">
        {{
          hasCompanyPe
            ? 'No profitable listed peer multiples were disclosed in the RHP’s “Basis for Issue Price” section.'
            : 'A normalized IPO P/E cannot be calculated from the disclosed financials.'
        }}
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Bar } from 'vue-chartjs'
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Tooltip,
} from 'chart.js'

ChartJS.register(Tooltip, Legend, BarElement, CategoryScale, LinearScale)

const props = defineProps({
  companyName: { type: String, required: true },
  normalizedPe: { type: Number, default: null },
  postPb: { type: Number, default: null },
  peers: { type: Array, required: true },
})

const validPeers = computed(() =>
  props.peers.filter(
    (peer) => typeof peer.pe_ratio === 'number' && Number.isFinite(peer.pe_ratio) && peer.pe_ratio > 0,
  ),
)
const hasPeers = computed(() => validPeers.value.length > 0)
const hasCompanyPe = computed(
  () => typeof props.normalizedPe === 'number' && Number.isFinite(props.normalizedPe),
)

const peerChartData = computed(() => ({
  labels: [
    `${props.companyName.split(' ').slice(0, 2).join(' ')} (IPO)`,
    ...validPeers.value.map((peer) => peer.name),
  ],
  datasets: [
    {
      label: 'P/E Ratio (x)',
      data: [props.normalizedPe, ...validPeers.value.map((peer) => peer.pe_ratio)],
      backgroundColor: ['#1d4ed8', ...validPeers.value.map(() => '#94a3b8')],
      borderRadius: 6,
    },
  ],
}))

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: { legend: { display: false } },
  scales: {
    y: { beginAtZero: true, grid: { color: '#f1f5f9' } },
    x: { grid: { display: false } },
  },
}

function multiple(value) {
  return value === null || value === undefined ? 'N/M' : value
}
</script>
