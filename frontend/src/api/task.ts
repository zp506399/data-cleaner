import request from './request'
import type { TaskCreate, TaskResponse, TaskUpdate } from '@/types'

export const getTasks = () => request.get<TaskResponse[]>('/tasks')
export const getTask = (id: number) => request.get<TaskResponse>(`/tasks/${id}`)
export const createTask = (data: TaskCreate) => request.post<TaskResponse>('/tasks', data)
export const updateTask = (id: number, data: TaskUpdate) =>
  request.put<TaskResponse>(`/tasks/${id}`, data)
export const deleteTask = (id: number) => request.delete(`/tasks/${id}`)

export type { TaskCreate, TaskResponse, TaskUpdate }
