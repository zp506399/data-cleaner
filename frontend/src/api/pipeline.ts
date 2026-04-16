import request from './request'

export const executePipeline = (taskId: number) =>
  request.post('/pipeline/execute', { task_id: taskId })

export const getPipelineStatus = (taskId: number) =>
  request.get(`/pipeline/status/${taskId}`)
