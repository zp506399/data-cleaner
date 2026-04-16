import request from './request'

export interface DictionaryCreate {
  name: string
  group_name?: string
  source?: string
  source_config?: Record<string, any>
  fields?: any[]
}

export interface DictionaryResponse {
  id: number
  name: string
  group_name: string
  source: string
  source_config: Record<string, any> | null
  version: string
  fields: any[]
  created_at: string
  updated_at: string
}

export const getDictionaries = () => request.get<DictionaryResponse[]>('/dictionaries')
export const getDictionary = (id: number) => request.get<DictionaryResponse>(`/dictionaries/${id}`)
export const createDictionary = (data: DictionaryCreate) => request.post<DictionaryResponse>('/dictionaries', data)
export const updateDictionary = (id: number, data: Partial<DictionaryCreate>) =>
  request.put<DictionaryResponse>(`/dictionaries/${id}`, data)
export const deleteDictionary = (id: number) => request.delete(`/dictionaries/${id}`)
export const importFromExcel = (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  return request.post('/dictionaries/import/excel', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  })
}
