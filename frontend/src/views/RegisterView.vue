<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/authStore'

const auth = useAuthStore()
const router = useRouter()
const fullName = ref('')
const email = ref('')
const profile = ref('BOTH')
const password = ref('')
const confirmPassword = ref('')
const termsAccepted = ref(false)
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  if (password.value !== confirmPassword.value) {
    error.value = 'Passwords do not match.'
    return
  }
  loading.value = true
  try {
    await auth.register({
      full_name: fullName.value,
      email: email.value,
      investor_profile: profile.value,
      password: password.value,
      terms_accepted: termsAccepted.value,
    })
    await router.push({ path: '/login', query: { registered: '1' } })
  } catch (requestError) {
    error.value = requestError.response?.data?.error || 'Unable to create your account. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page register-page">
    <section class="auth-card register-card card border-0 shadow-sm">
      <div class="auth-card-body card-body">
        <p class="eyebrow">START YOUR RESEARCH</p>
        <h1>Create your account</h1>
        <p class="auth-subtitle">A clearer view of every pre-IPO opportunity.</p>

        <div v-if="error" class="alert alert-danger py-2" role="alert">{{ error }}</div>
        <form @submit.prevent="submit">
          <div class="mb-3">
            <label for="full-name" class="form-label">Full name</label>
            <input id="full-name" v-model="fullName" class="form-control" autocomplete="name" required />
          </div>
          <div class="mb-3">
            <label for="email" class="form-label">Email</label>
            <input id="email" v-model="email" class="form-control" type="email" autocomplete="email" required />
          </div>
          <div class="mb-3">
            <label for="profile" class="form-label">Primary investing horizon</label>
            <select id="profile" v-model="profile" class="form-select">
              <option value="BOTH">Both (short-term + long-term)</option>
              <option value="SHORT_TERM">Short-term listing</option>
              <option value="LONG_TERM">Long-term (1–5 years)</option>
            </select>
          </div>
          <div class="row">
            <div class="col-sm-6 mb-3">
              <label for="password" class="form-label">Password</label>
              <input
                id="password"
                v-model="password"
                class="form-control"
                type="password"
                minlength="8"
                autocomplete="new-password"
                required
              />
            </div>
            <div class="col-sm-6 mb-3">
              <label for="confirm-password" class="form-label">Confirm password</label>
              <input
                id="confirm-password"
                v-model="confirmPassword"
                class="form-control"
                type="password"
                minlength="8"
                autocomplete="new-password"
                required
              />
            </div>
          </div>
          <div class="form-check mb-3">
            <input id="terms" v-model="termsAccepted" class="form-check-input" type="checkbox" required />
            <label for="terms" class="form-check-label">
              I agree to the terms and understand this is research, not investment advice.
            </label>
          </div>
          <button class="btn btn-primary w-100" type="submit" :disabled="loading">
            {{ loading ? 'Creating account…' : 'Create account' }}
          </button>
        </form>
        <p class="auth-switch mb-0">
          Already have an account? <RouterLink to="/login">Sign in</RouterLink>
        </p>
      </div>
    </section>
  </main>
</template>
