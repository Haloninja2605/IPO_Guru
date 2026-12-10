<template>
  <div class="card border-0 shadow-sm h-100">
    <div class="card-body">
      <div class="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-3">
        <div>
          <h2 class="h6 fw-bold mb-0">
            {{
              mode === 'balance'
                ? 'Pro-Forma Projected Balance Sheet (₹ Cr)'
                : 'Restated Financials & Cash Conversion (₹ Cr)'
            }}
          </h2>
          <div class="text-muted small">{{ book.capex_stress_test_note }}</div>
        </div>
        <div class="btn-group btn-group-sm" role="group" aria-label="Financial chart">
          <button
            class="btn"
            :class="mode === 'balance' ? 'btn-primary' : 'btn-outline-secondary'"
            type="button"
            @click="mode = 'balance'"
          >
            Pro-Forma BS
          </button>
          <button
            class="btn"
            :class="mode === 'trend' ? 'btn-primary' : 'btn-outline-secondary'"
            type="button"
            @click="mode = 'trend'"
          >
            3-Yr Trend
          </button>
        </div>
      </div>

      <div class="analysis-chart">
        <Bar v-if="mode === 'balance'" :data="balanceChartData" :options="chartOptions" />
        <Bar v-else :data="trendChartData" :options="chartOptions" />
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Bar } from 'vue-chartjs'
import {
  BarElement,
  CategoryScale,
  Chart as ChartJS,
  Legend,
  LinearScale,
  Title,
  Tooltip,
} from 'chart.js'

ChartJS.register(Title, Tooltip, Legend, BarElement, CategoryScale, LinearScale)

const props = defineProps({
  book: { type: Object, required: true },
  financials: { type: Array, required: true },
  postEquityCr: { type: Number, required: true },
})

const mode = ref('balance')

const balanceChartData = computed(() => ({
  labels: ['Net Worth (Equity)', 'Total Borrowings (Debt)'],
  datasets: [
    {
      label: 'Pre-IPO',
      backgroundColor: '#94a3b8',
      borderRadius: 6,
      data: [props.book.pre_ipo_net_worth_cr, props.book.pre_ipo_debt_cr],
    },
    {
      label: 'Post-IPO Pro-Forma',
      backgroundColor: '#1d4ed8',
      borderRadius: 6,
      data: [props.postEquityCr, props.book.post_ipo_debt_cr],
    },
  ],
}))

const trendChartData = computed(() => ({
  labels: props.financials.map((financial) => `${financial.period_label} (${financial.months}M)`),
  datasets: [
    {
      label: 'Revenue (₹ Cr)',
      backgroundColor: '#cbd5e1',
      borderRadius: 4,
      data: props.financials.map((financial) => financial.revenue_cr),
    },
    {
      label: 'PAT (₹ Cr)',
      backgroundColor: '#2563eb',
      borderRadius: 4,
      data: props.financials.map((financial) => financial.pat_cr),
    },
    {
      label: 'Operating Cash Flow (₹ Cr)',
      backgroundColor: '#16a34a',
      borderRadius: 4,
      data: props.financials.map((financial) => financial.cfo_cr),
    },
  ],
}))

const chartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { position: 'bottom' },
  },
  scales: {
    y: { beginAtZero: true, grid: { color: '#f1f5f9' } },
    x: { grid: { display: false } },
  },
}
</script>
