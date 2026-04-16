export type TaskStatus = 'draft' | 'running' | 'completed' | 'failed'

export type SourceType = 'excel' | 'csv' | 'database'

export type ValidateResult = 'pass' | 'fail' | 'skip'

export type FailAction = 'nullify' | 'discard'

export interface PluginBinding {
  id?: number
  plugin_name: string
  is_required: boolean
  fail_action: FailAction
  plugin_params: Record<string, any>
  sort_order: number
}

export interface FieldMappingItem {
  id?: number
  excel_header: string
  db_field: string
  is_core: boolean
  sort_order: number
  plugins: PluginBinding[]
}

export interface ResultSummary {
  total: number
  valid_count: number
  discarded_count: number
  field_nullified: Record<string, number>
  discarded_data?: Array<Record<string, any>>
  export_file?: string
  stage_results?: Record<string, any>
}

export interface DbConnectionConfig {
  db_type: 'mysql' | 'postgresql' | 'sqlite'
  host: string
  port: number
  database: string
  username: string
  password: string
  query: string
}

export interface TaskCreate {
  name: string
  source_type: SourceType
  source_config?: Record<string, any>
  template_id?: number | null
}

export interface TaskUpdate {
  name?: string
  source_config?: Record<string, any>
  template_id?: number | null
}

export interface TaskResponse {
  id: number
  name: string
  source_type: SourceType
  source_config: Record<string, any>
  status: TaskStatus
  template_id: number | null
  result_summary: ResultSummary | null
  created_at: string
  updated_at: string
}
