import { createApp } from 'vue'
import App from './App.vue'
import router from './router'
import { initStore } from './lib/store'
import './style.css'

initStore().finally(() => {
  createApp(App).use(router).mount('#app')
})
