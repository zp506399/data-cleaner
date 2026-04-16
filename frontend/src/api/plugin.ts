import request from './request'

export interface PluginInfo {
  name: string
  description: string
  version: string
  author?: string
  params_schema?: Record<string, any>
}

interface PluginListResponse {
  plugins?: PluginInfo[]
}

export async function getPlugins() {
  const response = await request.get<any, PluginInfo[] | PluginListResponse>('/plugins')
  return Array.isArray(response) ? response : response?.plugins ?? []
}

export async function getPluginConfig(name: string) {
  const plugin = await request.get<any, PluginInfo>(`/plugins/${name}`)
  return plugin?.params_schema ?? {}
}

export const uploadPlugin = (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  return request.post('/plugins/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
