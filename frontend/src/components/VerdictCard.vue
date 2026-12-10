<template>
  <div class="card border-0 shadow-sm h-100">
    <div class="card-body d-flex flex-column justify-content-between">
      <div>
        <h2 class="h6 fw-bold mb-3">
          <i class="bi bi-award text-primary me-2" aria-hidden="true"></i>
          Dual-Lens Verdict
        </h2>

        <div class="row g-2 mb-3">
          <div class="col-md-6">
            <div class="p-3 rounded border h-100" :class="shortTermClass">
              <div class="small text-uppercase fw-bold opacity-75">Short-Term (T+3 Listing)</div>
              <div class="fs-6 fw-bold my-1">{{ verdict.short_term_verdict }}</div>
              <p class="small mb-0">{{ verdict.short_term_rationale }}</p>
            </div>
          </div>
          <div class="col-md-6">
            <div class="p-3 rounded border h-100" :class="longTermClass">
              <div class="small text-uppercase fw-bold opacity-75">Long-Term (1–5 Year)</div>
              <div class="fs-6 fw-bold my-1">{{ verdict.long_term_verdict }}</div>
              <p class="small mb-0">{{ verdict.long_term_rationale }}</p>
            </div>
          </div>
        </div>

        <div class="row g-2 small mb-3">
          <div class="col-md-6">
            <div class="fw-bold text-success mb-1">
              <i class="bi bi-rocket-takeoff me-1" aria-hidden="true"></i>Top 3 Profit Catalysts
            </div>
            <ul class="ps-3 mb-0">
              <li v-for="(catalyst, index) in verdict.top_3_catalysts" :key="index" class="mb-1">
                {{ catalyst }}
              </li>
            </ul>
          </div>
          <div class="col-md-6">
            <div class="fw-bold text-danger mb-1">
              <i class="bi bi-exclamation-triangle me-1" aria-hidden="true"></i>
              Top 3 Deal-Breaker Risks
            </div>
            <ul class="ps-3 mb-0">
              <li v-for="(risk, index) in verdict.top_3_risks" :key="index" class="mb-1">
                {{ risk }}
              </li>
            </ul>
          </div>
        </div>

        <div class="p-2 px-3 rounded bg-light border small mb-3">
          <div class="fw-bold mb-1">
            <i class="bi bi-bell text-primary me-1" aria-hidden="true"></i>
            Pre-Open Triggers to Verify Before Bidding
          </div>
          <ul class="ps-3 mb-0">
            <li v-for="(trigger, index) in verdict.pre_open_triggers" :key="index">
              {{ trigger }}
            </li>
          </ul>
        </div>
      </div>

      <div class="alert alert-secondary py-2 px-3 small mb-0">
        <i class="bi bi-person-check-fill me-1" aria-hidden="true"></i>
        <em>{{ verdict.risk_ownership_note }}</em>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  verdict: { type: Object, required: true },
})

const shortTermClass = computed(() => {
  const value = props.verdict.short_term_verdict
  if (value.includes('STRONG APPLY')) {
    return 'border-success bg-success-subtle text-success-emphasis'
  }
  if (value.includes('SELECTIVE')) {
    return 'border-primary bg-primary-subtle text-primary-emphasis'
  }
  return 'border-danger bg-danger-subtle text-danger-emphasis'
})

const longTermClass = computed(() => {
  const value = props.verdict.long_term_verdict
  if (value === 'INVEST') return 'border-success bg-success-subtle text-success-emphasis'
  if (value.includes('WATCHLIST')) {
    return 'border-warning bg-warning-subtle text-warning-emphasis'
  }
  return 'border-danger bg-danger-subtle text-danger-emphasis'
})
</script>
