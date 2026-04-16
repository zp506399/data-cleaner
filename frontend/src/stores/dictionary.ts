import { defineStore } from 'pinia'
import { ref } from 'vue'
import {
  getDictionaries,
  createDictionary,
  updateDictionary,
  deleteDictionary,
  type DictionaryResponse,
  type DictionaryCreate
} from '@/api/dictionary'

export const useDictionaryStore = defineStore('dictionary', () => {
  const dictionaries = ref<DictionaryResponse[]>([])
  const loading = ref(false)

  async function fetchDictionaries() {
    loading.value = true
    try {
      dictionaries.value = await getDictionaries() as any
    } finally {
      loading.value = false
    }
  }

  async function addDictionary(data: DictionaryCreate) {
    const dict = await createDictionary(data) as any
    dictionaries.value.unshift(dict)
    return dict
  }

  async function updateExistingDictionary(id: number, data: DictionaryCreate) {
    const dict = await updateDictionary(id, data) as any
    dictionaries.value = dictionaries.value.map((item) => (item.id === id ? dict : item))
    return dict
  }

  async function removeDictionary(id: number) {
    await deleteDictionary(id)
    dictionaries.value = dictionaries.value.filter((item) => item.id !== id)
  }

  return {
    dictionaries,
    loading,
    fetchDictionaries,
    addDictionary,
    updateExistingDictionary,
    removeDictionary,
  }
})
