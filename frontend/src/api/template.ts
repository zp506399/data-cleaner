import request from './request'

export interface TemplateFieldMapping {
  excel_header: string
  db_field: string
  is_core: boolean
  sort_order: number
  plugins: Array<{
    plugin_name: string
    is_required: boolean
    fail_action: 'nullify' | 'discard'
    plugin_params: Record<string, any>
    sort_order: number
  }>
}

export interface TemplateDerivedField {
  field_name: string
  value_type: string
  value: string
}

export interface TemplateIdStrategy {
  field_name: string
  type: string
  prefix?: string
  sort_order?: number
}

export interface TemplateConfig {
  schema_version: number
  field_mappings: TemplateFieldMapping[]
  common_fields: TemplateDerivedField[]
  id_strategies: TemplateIdStrategy[]
}

export interface TemplatePayload {
  name: string
  description?: string
  config?: Record<string, any>
}

export interface TemplateResponse {
  id: number
  name: string
  description: string
  config: TemplateConfig
  created_at: string
  updated_at: string
}

export interface TemplateApplyPreview {
  template_id: number
  template_name: string
  task_id: number
  matched_headers: string[]
  missing_in_source: string[]
  new_in_source: string[]
  applied_common_fields: TemplateDerivedField[]
  applied_id_strategies: TemplateIdStrategy[]
}

export interface TemplateApplyResult {
  template_id: number
  template_name: string
  task_id: number
  applied_mappings: number
  applied_common_fields: number
  applied_id_strategies: number
}

export const getTemplates = () =>
  request.get('/templates') as unknown as Promise<TemplateResponse[]>
export const getTemplate = (id: number) =>
  request.get(`/templates/${id}`) as unknown as Promise<TemplateResponse>
export const createTemplate = (data: TemplatePayload) =>
  request.post('/templates', data) as unknown as Promise<TemplateResponse>
export const updateTemplate = (id: number, data: Partial<TemplatePayload>) =>
  request.put(`/templates/${id}`, data) as unknown as Promise<TemplateResponse>
export const deleteTemplate = (id: number) => request.delete(`/templates/${id}`)
export const previewApplyTemplate = (templateId: number, taskId: number) =>
  request.post(`/templates/${templateId}/apply-preview`, { task_id: taskId }) as unknown as Promise<TemplateApplyPreview>
export const applyTemplateToTask = (templateId: number, taskId: number) =>
  request.post(`/templates/${templateId}/apply`, { task_id: taskId }) as unknown as Promise<TemplateApplyResult>
