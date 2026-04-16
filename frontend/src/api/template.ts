import request from './request'

export interface TemplatePayload {
  name: string
  description?: string
  config?: Record<string, any>
}

export interface TemplateResponse {
  id: number
  name: string
  description: string
  config: Record<string, any>
  created_at: string
  updated_at: string
}

export const getTemplates = () => request.get('/templates') as Promise<TemplateResponse[]>
export const getTemplate = (id: number) => request.get(`/templates/${id}`) as Promise<TemplateResponse>
export const createTemplate = (data: TemplatePayload) =>
  request.post('/templates', data) as Promise<TemplateResponse>
export const updateTemplate = (id: number, data: Partial<TemplatePayload>) =>
  request.put(`/templates/${id}`, data) as Promise<TemplateResponse>
export const deleteTemplate = (id: number) => request.delete(`/templates/${id}`)
