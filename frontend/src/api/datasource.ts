import request from './request'

export const uploadFile = (taskId: number, file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  return request.post(`/datasource/upload?task_id=${taskId}`, formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}

/** 构建数据库连接字符串 */
function buildConnectionString(config: Record<string, any>): string {
  const { db_type, host, port, database, username, password } = config
  const driver = db_type === 'postgresql' ? 'postgresql+psycopg2' : 'mysql+pymysql'
  return `${driver}://${username}:${password}@${host}:${port}/${database}`
}

/** 测试数据库连接 */
export const testDbConnection = (config: Record<string, any>) =>
  request.post('/datasource/database/test-connection', {
    connection_string: buildConnectionString(config),
  })

/** 保存数据库连接配置 */
export const saveDbConfig = (taskId: number, config: Record<string, any>) =>
  request.post('/datasource/database/save-config', {
    connection_string: buildConnectionString(config),
    query: config.query || '',
    table_name: config.table_name || '',
  }, {
    params: { task_id: taskId },
  })

/** 获取数据预览 */
export const previewData = (taskId: number) =>
  request.post('/datasource/preview', null, { params: { task_id: taskId } })
