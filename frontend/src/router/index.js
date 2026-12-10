import { createRouter, createWebHistory } from 'vue-router'
import { useAuthStore } from '../stores/authStore'
import AnalysisView from '../views/AnalysisView.vue'
import DashboardView from '../views/DashboardView.vue'
import LoginView from '../views/LoginView.vue'
import RegisterView from '../views/RegisterView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/dashboard' },
    { path: '/login', component: LoginView, meta: { public: true } },
    { path: '/register', component: RegisterView, meta: { public: true } },
    { path: '/dashboard', component: DashboardView, meta: { requiresAuth: true } },
    {
      path: '/analysis/:id',
      name: 'Analysis',
      component: AnalysisView,
      meta: { requiresAuth: true },
    },
    { path: '/:pathMatch(.*)*', redirect: '/dashboard' },
  ],
})

router.beforeEach((to) => {
  return useAuthStore().ensureSession().then((isAuthenticated) => {
    if (to.meta.requiresAuth && !isAuthenticated) return '/login'
    if (to.meta.public && isAuthenticated) return '/dashboard'
  })
})

export default router
