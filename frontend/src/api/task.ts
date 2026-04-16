import request from './request'
import type { TaskCreate, TaskResponse } from '@/types'

export const getTasks = () => request.get<TaskResponse[]>('/tasks')
export const getTask = (id: number) => request.get<TaskResponse>(`/tasks/${id}`)
export const createTask = (data: TaskCreate) => request.post<TaskResponse>('/tasks', data)
export const deleteTask = (id: number) => request.delete(`/tasks/${id}`)

// 重新导出类型，保持向后兼容
export type { TaskCreate, TaskResponse }
