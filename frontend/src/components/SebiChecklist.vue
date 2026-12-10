<template>
  <div class="card border-0 shadow-sm h-100">
    <div class="card-body">
      <div class="d-flex justify-content-between align-items-center mb-3">
        <h2 class="h6 fw-bold mb-0">
          <i class="bi bi-shield-check text-primary me-2" aria-hidden="true"></i>
          SEBI ICDR Guardrails Checklist
        </h2>
        <span class="badge bg-light text-dark border">Plain English</span>
      </div>

      <div v-if="guardrails.length" class="d-flex flex-column gap-2">
        <div
          v-for="item in guardrails"
          :key="item.rule_id"
          class="p-2 px-3 rounded border bg-white"
        >
          <div class="d-flex justify-content-between align-items-center gap-2 mb-1">
            <span class="fw-semibold small">{{ item.title }}</span>
            <span class="badge" :class="badgeFor(item.status)">{{ item.status }}</span>
          </div>
          <div class="text-primary small fw-medium mb-1 analysis-provision">
            {{ item.sebi_provision }}
          </div>
          <div class="text-muted small analysis-explanation">
            {{ item.plain_english_explanation }}
          </div>
        </div>
      </div>
      <p v-else class="small text-muted mb-0">No guardrail findings were returned.</p>
    </div>
  </div>
</template>

<script setup>
defineProps({
  guardrails: { type: Array, required: true },
})

function badgeFor(status) {
  if (status === 'PASS') return 'bg-success'
  if (status === 'WARN') return 'bg-warning text-dark'
  if (status === 'FAIL') return 'bg-danger'
  return 'bg-info text-dark'
}
</script>
