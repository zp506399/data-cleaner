import request from './request'

export interface PluginInfo {
  name: string
  description: string
  version: string
  config_schema?: Record<string, any>
}

export const getPlugins = () => request.get<PluginInfo[]>('/plugins')
export const getPluginConfig = (name: string) => request.get(`/plugins/${name}/config`)
export const uploadPlugin = (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  return request.post('/plugins/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
