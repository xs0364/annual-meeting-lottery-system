import { createRouter, createWebHistory } from 'vue-router'
import JoinView from './views/JoinView.vue'
import WelcomeView from './views/WelcomeView.vue'
import HomeView from './views/HomeView.vue'
import GameView from './views/GameView.vue'
import DanmakuView from './views/DanmakuView.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: JoinView },
    { path: '/welcome', component: WelcomeView },
    { path: '/home', component: HomeView },
    { path: '/game', component: GameView },
    { path: '/danmaku', component: DanmakuView },
  ],
})

router.beforeEach((to) => {
  const token = localStorage.getItem('nh_token')
  if (to.path !== '/' && !token) return '/'
  if (to.path === '/' && token) return '/home'
  return true
})

export default router
