<script setup>
import { useRoute } from 'vue-router'
import { useTheme } from './composables/useTheme'

const route = useRoute()
const theme = useTheme()
</script>

<template>
  <div class="app-shell">
    <header v-if="route.meta.public" class="app-topbar">
      <RouterLink class="brand-mark" to="/dashboard" aria-label="IPO Guru home">
        <span class="brand-icon">IG</span>
        <span>IPO Guru</span>
      </RouterLink>
      <button
        class="btn btn-sm theme-toggle"
        type="button"
        :aria-label="`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`"
        @click="theme = theme === 'light' ? 'dark' : 'light'"
      >
        {{ theme === 'light' ? 'Dark mode' : 'Light mode' }}
      </button>
    </header>
    <RouterView />
  </div>
</template>
