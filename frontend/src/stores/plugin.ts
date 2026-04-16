import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getPlugins, type PluginInfo } from '@/api/plugin'

export const usePluginStore = defineStore('plugin', () => {
  const plugins = ref<PluginInfo[]>([])
  const loading = ref(false)

  async function fetchPlugins() {
    loading.value = true
    try {
      plugins.value = await getPlugins()
    } catch {
      plugins.value = []
    } finally {
      loading.value = false
    }
  }

  return { plugins, loading, fetchPlugins }
})
