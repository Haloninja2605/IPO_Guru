<script setup>
import { computed } from 'vue'
import { useAnalysisStore } from '../stores/analysisStore'

const store = useAnalysisStore()
const task = computed(() => store.activeTask)
const steps = [
  { num: 1, label: 'RHP extractor' },
  { num: 2, label: 'Company and sanctions' },
  { num: 3, label: 'Book methods math' },
  { num: 4, label: 'SEBI guardrails' },
  { num: 5, label: 'Verdict and audit' },
]
const badgeClass = computed(() => {
  if (task.value?.state === 'SUCCESS') return 'text-bg-success'
  if (['FAILURE', 'REVOKED'].includes(task.value?.state)) return 'text-bg-danger'
  return 'text-bg-primary'
})
</script>

<template>
  <section v-if="task" class="card border-0 shadow-sm mb-4" aria-live="polite">
    <div class="card-body p-3 p-md-4">
      <div class="d-flex justify-content-between align-items-center gap-2 mb-2">
        <h2 class="h6 fw-bold mb-0">
          <i class="bi bi-gear-wide-connected text-primary me-2" aria-hidden="true"></i>
          Async analysis progress
        </h2>
        <span class="badge" :class="badgeClass">
          {{ task.state }} · {{ task.progress }}%
        </span>
      </div>

      <div
        class="progress mb-3"
        style="height: 10px"
        role="progressbar"
        :aria-valuenow="task.progress"
        aria-valuemin="0"
        aria-valuemax="100"
        :aria-label="`Analysis ${task.progress}% complete`"
      >
        <div
          class="progress-bar progress-bar-striped"
          :class="{
            'progress-bar-animated': ['PENDING', 'STARTED', 'PROGRESS'].includes(task.state),
            'bg-success': task.state === 'SUCCESS',
            'bg-danger': ['FAILURE', 'REVOKED'].includes(task.state),
          }"
          :style="{ width: `${task.progress}%` }"
        ></div>
      </div>

      <div class="row g-2 small">
        <div v-for="step in steps" :key="step.num" class="col-md-4 col-lg">
          <div
            class="p-2 rounded border d-flex align-items-center gap-2 h-100"
            :class="
              task.step_number >= step.num
                ? 'border-success bg-success-subtle text-success-emphasis'
                : 'bg-body-tertiary text-secondary'
            "
          >
            <i
              :class="
                task.step_number >= step.num
                  ? 'bi bi-check-circle-fill text-success'
                  : 'bi bi-circle'
              "
              aria-hidden="true"
            ></i>
            <span class="fw-semibold">{{ step.label }}</span>
          </div>
        </div>
      </div>

      <div class="text-secondary small mt-2">{{ task.message }}</div>
      <div v-if="store.pollingError" class="text-warning-emphasis small mt-2" role="status">
        {{ store.pollingError }}
      </div>
    </div>
  </section>
</template>
