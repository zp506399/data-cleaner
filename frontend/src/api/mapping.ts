import request from './request'

export interface MappingItemPayload {
  excel_header: string
  db_field: string
  is_core: boolean
  sort_order: number
  plugins: {
    plugin_name: string
    is_required: boolean
    fail_action: 'nullify' | 'discard'
    plugin_params: Record<string, any>
    sort_order: number
  }[]
}

export const saveMappings = (taskId: number, mappings: MappingItemPayload[]) =>
  request.put(`/mappings/task/${taskId}`, { mappings })

export const getMappings = (taskId: number) => request.get(`/mappings/task/${taskId}`)

export const autoSuggest = (taskId: number) =>
  request.post(`/mappings/auto-suggest/${taskId}`)
