<template>
  <div class="row g-3 mb-4">
    <div class="col-sm-6 col-xl-3">
      <div class="card border-0 shadow-sm h-100">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-center text-muted small mb-1">
            <span>Post-Issue P/E (Normalized)</span>
            <i class="bi bi-calculator text-primary" aria-hidden="true"></i>
          </div>
          <h3 class="fw-bold mb-1">{{ multiple(metrics.normalizedPe) }}x</h3>
          <div class="small" :class="discountClass">
            Headline: {{ multiple(metrics.headlinePe) }}x
            <span v-if="metrics.impliedDiscount !== null">
              ·
              {{
                metrics.impliedDiscount >= 0
                  ? `${metrics.impliedDiscount}% discount`
                  : `${Math.abs(metrics.impliedDiscount)}% premium`
              }}
              vs peers
            </span>
          </div>
        </div>
      </div>
    </div>

    <div class="col-sm-6 col-xl-3">
      <div class="card border-0 shadow-sm h-100">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-center text-muted small mb-1">
            <span>Pro-Forma Debt-to-Equity</span>
            <i class="bi bi-bank text-primary" aria-hidden="true"></i>
          </div>
          <h3 class="fw-bold mb-1">{{ multiple(metrics.postDe) }}x</h3>
          <div class="small text-muted">
            Pre-IPO: {{ multiple(book.pre_ipo_de_ratio) }}x · Stress:
            <span class="badge ms-1" :class="stressBadge">
              {{ book.capex_stress_test_status }}
            </span>
          </div>
        </div>
      </div>
    </div>

    <div class="col-sm-6 col-xl-3">
      <div class="card border-0 shadow-sm h-100">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-center text-muted small mb-1">
            <span>3-Yr CFO / PAT Conversion</span>
            <i class="bi bi-cash-coin text-primary" aria-hidden="true"></i>
          </div>
          <h3
            class="fw-bold mb-1"
            :class="book.cash_conversion_status === 'PASS' ? 'text-success' : 'text-danger'"
          >
            {{ book.cfo_to_pat_3yr_pct }}%
          </h3>
          <div class="small text-muted">
            Target ≥ 75% · Cum. CFO: ₹{{ book.cumulative_3yr_cfo_cr }} Cr
          </div>
        </div>
      </div>
    </div>

    <div class="col-sm-6 col-xl-3">
      <div class="card border-0 shadow-sm h-100">
        <div class="card-body">
          <div class="d-flex justify-content-between align-items-center text-muted small mb-1">
            <span>Fresh Issue vs. OFS Mix</span>
            <i class="bi bi-pie-chart text-primary" aria-hidden="true"></i>
          </div>
          <h3 class="fw-bold mb-1">{{ book.fresh_issue_pct }}% Fresh</h3>
          <div class="small text-muted">
            OFS: {{ book.ofs_pct }}% · Post MCap: ₹{{ metrics.postMcap }} Cr
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  book: { type: Object, required: true },
  metrics: { type: Object, required: true },
})

const discountClass = computed(() => {
  if (props.metrics.impliedDiscount === null) return 'text-muted'
  return props.metrics.impliedDiscount >= 20
    ? 'text-success fw-semibold'
    : 'text-warning-emphasis'
})

const stressBadge = computed(() => {
  const status = props.book.capex_stress_test_status
  if (status === 'PASS') return 'bg-success'
  if (status === 'FAIL') return 'bg-danger'
  return 'bg-warning text-dark'
})

function multiple(value) {
  return value === null || value === undefined ? 'N/M' : value
}
</script>
