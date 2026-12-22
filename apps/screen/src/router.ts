import { createRouter, createWebHistory } from 'vue-router'
import ScreenView from './views/ScreenView.vue'
import ControlView from './views/ControlView.vue'

export default createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', component: ScreenView },
    { path: '/control', component: ControlView },
  ],
})
