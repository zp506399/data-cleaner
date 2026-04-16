import { defineStore } from 'pinia'
import { ref } from 'vue'
import { getTasks, getTask, createTask, updateTask, deleteTask } from '@/api/task'
import type { TaskResponse, TaskCreate, TaskUpdate } from '@/types'

export const useTaskStore = defineStore('task', () => {
  const tasks = ref<TaskResponse[]>([])
  const currentTask = ref<TaskResponse | null>(null)
  const loading = ref(false)

  async function fetchTasks() {
    loading.value = true
    try {
      const res = await getTasks() as any
      tasks.value = res.data ?? res
    } finally {
      loading.value = false
    }
  }

  async function fetchTask(id: number) {
    loading.value = true
    try {
      const res = await getTask(id) as any
      currentTask.value = res.data ?? res
    } finally {
      loading.value = false
    }
  }

  async function addTask(data: TaskCreate) {
    const res = await createTask(data) as any
    const task: TaskResponse = res.data ?? res
    tasks.value.unshift(task)
    return task
  }

  async function updateCurrentTask(id: number, data: TaskUpdate) {
    const res = await updateTask(id, data) as any
    const task: TaskResponse = res.data ?? res
    currentTask.value = task
    tasks.value = tasks.value.map((item) => (item.id === id ? task : item))
    return task
  }

  async function removeTask(id: number) {
    await deleteTask(id)
    tasks.value = tasks.value.filter((item) => item.id !== id)
  }

  return { tasks, currentTask, loading, fetchTasks, fetchTask, addTask, updateCurrentTask, removeTask }
})
