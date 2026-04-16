/** 清洗任务状态 */
export type TaskStatus = 'draft' | 'running' | 'completed' | 'failed'

/** 数据源类型 */
export type SourceType = 'excel' | 'csv' | 'database'

/** 校验结果 */
export type ValidateResult = 'pass' | 'fail' | 'skip'

/** 校验失败动作 */
export type FailAction = 'nullify' | 'discard'

/** 插件绑定 */
export interface PluginBinding {
  id?: number
  plugin_name: string
  is_required: boolean
  fail_action: FailAction
  plugin_params: Record<string, any>
  sort_order: number
}

/** 字段映射 */
export interface FieldMappingItem {
  id?: number
  excel_header: string
  db_field: string
  is_core: boolean
  sort_order: number
  plugins: PluginBinding[]
}

/** 清洗结果摘要 */
export interface ResultSummary {
  total: number
  valid_count: number
  discarded_count: number
  field_nullified: Record<string, number>
}

/** 数据库连接配置 */
export interface DbConnectionConfig {
  db_type: 'mysql' | 'postgresql' | 'sqlite'
  host: string
  port: number
  database: string
  username: string
  password: string
  query: string
}

/** 任务创建请求 */
export interface TaskCreate {
  name: string
  source_type: SourceType
  source_config?: Record<string, any>
}

/** 任务响应 */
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
