<template>
  <Teleport to="body">
    <div
      v-if="visible"
      class="modal d-block"
      tabindex="-1"
      role="dialog"
      aria-modal="true"
      aria-labelledby="powerbi-modal-title"
      @click.self="emit('close')"
    >
      <div class="modal-dialog modal-xl modal-dialog-centered modal-dialog-scrollable">
        <div class="modal-content border-0 shadow">
          <div class="modal-header">
            <h2 id="powerbi-modal-title" class="modal-title fs-5 fw-bold">
              Power BI · {{ companyName }}
            </h2>
            <button
              type="button"
              class="btn-close"
              aria-label="Close"
              @click="emit('close')"
            ></button>
          </div>

          <div class="modal-body">
            <div v-if="loadingConfig" class="text-center py-4" role="status">
              <span class="spinner-border spinner-border-sm me-2" aria-hidden="true"></span>
              Checking Power BI configuration…
            </div>
            <div v-else-if="statusError" class="alert alert-warning" role="alert">
              {{ statusError }}
            </div>
            <template v-else-if="!configured">
              <div class="alert alert-info" role="status">
                Live Power BI publishing is not configured. You can still download the
                CSV star-schema kit and import it in Power BI Desktop.
              </div>
              <button
                class="btn btn-primary"
                type="button"
                :disabled="busy"
                @click="emit('fallback')"
              >
                <span
                  v-if="busy"
                  class="spinner-border spinner-border-sm me-2"
                  aria-hidden="true"
                ></span>
                Download Power BI kit (.zip)
              </button>
            </template>
            <template v-else>
              <p class="small text-muted">
                Publish this analysis to the configured Power BI dataset and create a
                short-lived view-only embed token.
              </p>
              <button
                v-if="!embedData"
                class="btn btn-primary"
                type="button"
                :disabled="busy"
                @click="connect"
              >
                <span
                  v-if="busy"
                  class="spinner-border spinner-border-sm me-2"
                  aria-hidden="true"
                ></span>
                Publish and open report
              </button>
              <div v-if="error" class="alert alert-danger mt-3 mb-0" role="alert">
                {{ error }}
              </div>
              <div
                v-if="embedData"
                ref="embedContainer"
                class="powerbi-embed-frame mt-3"
                aria-label="Embedded Power BI report"
              ></div>
            </template>
          </div>
          <div class="modal-footer">
            <button
              class="btn btn-outline-secondary"
              type="button"
              @click="emit('close')"
            >
              Close
            </button>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup>
import { nextTick, ref, watch } from 'vue'
import { useAnalysisStore } from '../stores/analysisStore'

const props = defineProps({
  visible: { type: Boolean, default: false },
  analysisId: { type: [String, Number], required: true },
  companyName: { type: String, default: 'IPO report' },
})
const emit = defineEmits(['close', 'fallback'])
const store = useAnalysisStore()

const loadingConfig = ref(false)
const configured = ref(false)
const statusError = ref('')
const busy = ref(false)
const error = ref('')
const embedData = ref(null)
const embedContainer = ref(null)
let powerbiService = null
let embeddedElement = null

watch(
  () => props.visible,
  async (visible) => {
    if (!visible) {
      resetEmbed()
      return
    }
    loadingConfig.value = true
    statusError.value = ''
    try {
      const status = await store.fetchPowerBIStatus()
      configured.value = status.configured
    } catch (requestError) {
      statusError.value =
        requestError.response?.data?.error ||
        'Could not check the Power BI connection status.'
    } finally {
      loadingConfig.value = false
    }
  },
)

async function connect() {
  busy.value = true
  error.value = ''
  try {
    embedData.value = await store.pushReportToPowerBI(props.analysisId)
    await nextTick()
    const pbi = await import('powerbi-client')
    powerbiService = new pbi.service.Service(
      pbi.factories.hpmFactory,
      pbi.factories.wpmpFactory,
      pbi.factories.routerFactory,
    )
    embeddedElement = embedContainer.value
    const report = powerbiService.embed(embedContainer.value, {
      type: 'report',
      id: embedData.value.report_id,
      embedUrl: embedData.value.embed_url,
      accessToken: embedData.value.embed_token,
      tokenType: pbi.models.TokenType.Embed,
      permissions: pbi.models.Permissions.Read,
      settings: {
        panes: {
          filters: { visible: false },
          pageNavigation: { visible: false },
        },
      },
    })
    report.on('error', () => {
      error.value = 'The Power BI report could not be embedded.'
    })
  } catch (requestError) {
    embedData.value = null
    error.value =
      requestError.response?.data?.error ||
      requestError.message ||
      'Could not connect to Power BI.'
  } finally {
    busy.value = false
  }
}

function resetEmbed() {
  if (powerbiService && embeddedElement) {
    powerbiService.reset(embeddedElement)
  }
  powerbiService = null
  embeddedElement = null
  embedData.value = null
  error.value = ''
}
</script>

<style scoped>
.modal {
  background: rgb(15 23 42 / 55%);
}

.powerbi-embed-frame {
  min-height: 65vh;
  width: 100%;
}
</style>
