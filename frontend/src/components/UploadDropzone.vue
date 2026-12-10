<script setup>
import { reactive, ref } from 'vue'
import { useAnalysisStore } from '../stores/analysisStore'

const MAX_FILE_SIZE = 60 * 1024 * 1024
const store = useAnalysisStore()
const fileInput = ref(null)
const selectedFile = ref(null)
const isDragging = ref(false)
const uploading = ref(false)
const error = ref('')

const meta = reactive({
  company_name: '',
  segment: 'MAINBOARD',
  price_band_floor: '',
  price_band_cap: '',
  lot_size: '',
})

function openFilePicker() {
  fileInput.value?.click()
}

function handleDrop(event) {
  isDragging.value = false
  const file = event.dataTransfer?.files?.[0]
  if (file) validateAndSet(file)
}

function handleFileSelect(event) {
  const file = event.target.files?.[0]
  if (file) validateAndSet(file)
}

function validateAndSet(file) {
  error.value = ''
  if (!file.name.toLowerCase().endsWith('.pdf')) {
    error.value = 'Only PDF files are supported.'
    return
  }
  if (file.size > MAX_FILE_SIZE) {
    error.value = 'The PDF must be 60 MB or smaller.'
    return
  }
  selectedFile.value = file
}

async function submitUpload() {
  if (!selectedFile.value || uploading.value) return
  uploading.value = true
  error.value = ''
  try {
    const formData = new FormData()
    formData.append('file', selectedFile.value)
    Object.entries(meta).forEach(([key, value]) => {
      if (value !== '') formData.append(key, value)
    })
    await store.uploadRhp(formData)
    selectedFile.value = null
    if (fileInput.value) fileInput.value.value = ''
  } catch (uploadError) {
    error.value =
      uploadError.response?.data?.error || 'The PDF upload could not be completed.'
  } finally {
    uploading.value = false
  }
}
</script>

<template>
  <section class="card border-0 shadow-sm mb-4" aria-labelledby="upload-heading">
    <div class="card-body p-3 p-md-4">
      <h2 id="upload-heading" class="h6 fw-bold mb-3">
        <i class="bi bi-cloud-arrow-up text-primary me-2" aria-hidden="true"></i>
        Upload Red Herring Prospectus (RHP)
      </h2>

      <div v-if="error" class="alert alert-danger py-2 small" role="alert">
        {{ error }}
      </div>

      <div
        class="upload-placeholder text-center rounded-3 p-4 mb-3"
        :class="{ 'border-primary bg-primary-subtle': isDragging }"
        role="button"
        tabindex="0"
        :aria-label="selectedFile ? `Selected file: ${selectedFile.name}` : 'Choose or drop an RHP PDF'"
        @click="openFilePicker"
        @keydown.enter.prevent="openFilePicker"
        @keydown.space.prevent="openFilePicker"
        @dragover.prevent="isDragging = true"
        @dragleave.prevent="isDragging = false"
        @drop.prevent="handleDrop"
      >
        <input
          ref="fileInput"
          class="visually-hidden"
          type="file"
          accept=".pdf,application/pdf"
          @change="handleFileSelect"
        />
        <i class="bi bi-file-earmark-pdf upload-icon text-danger" aria-hidden="true"></i>
        <div class="fw-semibold mt-2">
          {{ selectedFile ? selectedFile.name : 'Drag and drop an RHP PDF, or click to browse' }}
        </div>
        <div class="text-secondary small mt-1">Mainboard and SME prospectuses · up to 60 MB</div>
      </div>

      <div class="row g-2 mb-3">
        <div class="col-md-4">
          <label class="form-label small mb-1" for="company-name">Company name (optional)</label>
          <input
            id="company-name"
            v-model="meta.company_name"
            class="form-control form-control-sm"
            maxlength="200"
            placeholder="Defaults to the file name"
          />
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1" for="ipo-segment">Segment</label>
          <select id="ipo-segment" v-model="meta.segment" class="form-select form-select-sm">
            <option value="MAINBOARD">Mainboard</option>
            <option value="SME">SME</option>
          </select>
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1" for="price-floor">Floor price (₹)</label>
          <input
            id="price-floor"
            v-model="meta.price_band_floor"
            class="form-control form-control-sm"
            type="number"
            min="0.01"
            step="0.01"
            placeholder="Optional"
          />
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1" for="price-cap">Cap price (₹)</label>
          <input
            id="price-cap"
            v-model="meta.price_band_cap"
            class="form-control form-control-sm"
            type="number"
            min="0.01"
            step="0.01"
            placeholder="Optional"
          />
        </div>
        <div class="col-md-2">
          <label class="form-label small mb-1" for="lot-size">Lot size</label>
          <input
            id="lot-size"
            v-model="meta.lot_size"
            class="form-control form-control-sm"
            type="number"
            min="1"
            step="1"
            placeholder="Optional"
          />
        </div>
      </div>

      <button
        class="btn btn-primary btn-sm px-4"
        type="button"
        :disabled="!selectedFile || uploading"
        @click="submitUpload"
      >
        <i class="bi bi-cpu me-1" aria-hidden="true"></i>
        {{ uploading ? 'Queueing...' : 'Run RHP analysis' }}
      </button>
    </div>
  </section>
</template>
