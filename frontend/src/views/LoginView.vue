<script setup>
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '../stores/authStore'

const auth = useAuthStore()
const router = useRouter()
const email = ref('')
const password = ref('')
const error = ref('')
const loading = ref(false)

async function submit() {
  error.value = ''
  loading.value = true
  try {
    await auth.login({ email: email.value, password: password.value })
    await router.push('/dashboard')
  } catch (requestError) {
    error.value = requestError.response?.data?.error || 'Unable to sign in. Please try again.'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <main class="auth-page">
    <section class="auth-card card border-0 shadow-sm">
      <div class="auth-card-body card-body">
        <div class="auth-emblem" aria-hidden="true">
          <span class="emblem-shield">◆</span>
          <span class="emblem-lock">●</span>
        </div>
        <p class="eyebrow">YOUR PRE-IPO WORKSPACE</p>
        <h1>Welcome back</h1>
        <p class="auth-subtitle">Sign in to continue your investment research.</p>

        <div v-if="$route.query.registered" class="alert alert-success py-2" role="status">
          Account created. You can now sign in.
        </div>
        <div v-if="$route.query.logout_error" class="alert alert-warning py-2" role="alert">
          This device was signed out, but server-side token revocation could not be confirmed.
        </div>
        <div v-if="error" class="alert alert-danger py-2" role="alert">{{ error }}</div>
        <form @submit.prevent="submit">
          <div class="mb-3">
            <label for="email" class="form-label">Email</label>
            <input id="email" v-model="email" class="form-control" type="email" autocomplete="email" required />
          </div>
          <div class="mb-4">
            <label for="password" class="form-label">Password</label>
            <input
              id="password"
              v-model="password"
              class="form-control"
              type="password"
              autocomplete="current-password"
              required
            />
          </div>
          <button class="btn btn-primary w-100" type="submit" :disabled="loading">
            {{ loading ? 'Signing in…' : 'Sign in' }}
          </button>
        </form>
        <p class="auth-switch mb-0">
          New to IPO Guru? <RouterLink to="/register">Create an account</RouterLink>
        </p>
      </div>
    </section>
    <p class="auth-footnote">Research with clarity. Invest with conviction.</p>
  </main>
</template>
