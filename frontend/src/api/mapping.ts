import request from './request'

export interface MappingCreate {
  task_id: number
  mappings: {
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
  }[]
}

export const saveMappings = (data: MappingCreate) => request.post('/mappings', data)
export const getMappings = (taskId: number) => request.get(`/mappings/${taskId}`)
export const autoSuggest = (taskId: number) => request.post('/mappings/auto-suggest', { task_id: taskId })
