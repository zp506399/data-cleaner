import request from './request'

export const exportExcel = (taskId: number) =>
  request.get(`/export/excel/${taskId}`, { responseType: 'blob' })

export const exportReport = (taskId: number) =>
  request.get(`/export/report/${taskId}`, { responseType: 'blob' })
