import { ref, watch } from 'vue'

const theme = ref(localStorage.getItem('ipo-guru-theme') || 'light')

watch(
  theme,
  (value) => {
    document.documentElement.setAttribute('data-bs-theme', value)
    localStorage.setItem('ipo-guru-theme', value)
  },
  { immediate: true },
)

export function useTheme() {
  return theme
}
