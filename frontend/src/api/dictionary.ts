import request from './request'

export interface DictionaryValue {
  label: string
  code: string
}

export interface DictionaryCreate {
  name: string
  group_name?: string
  source?: string
  source_config?: Record<string, any> | null
  version?: string
  values?: DictionaryValue[]
}

export interface DictionaryResponse {
  id: number
  name: string
  group_name: string
  source: string
  source_config: Record<string, any> | null
  version: string
  values: DictionaryValue[]
  created_at: string
  updated_at: string
}

export const getDictionaries = () =>
  request.get<DictionaryResponse[]>('/dictionaries') as unknown as Promise<DictionaryResponse[]>
export const getDictionary = (id: number) =>
  request.get<DictionaryResponse>(`/dictionaries/${id}`) as unknown as Promise<DictionaryResponse>
export const createDictionary = (data: DictionaryCreate) =>
  request.post<DictionaryResponse>('/dictionaries', data) as unknown as Promise<DictionaryResponse>
export const updateDictionary = (id: number, data: Partial<DictionaryCreate>) =>
  request.put<DictionaryResponse>(`/dictionaries/${id}`, data) as unknown as Promise<DictionaryResponse>
export const deleteDictionary = (id: number) => request.delete(`/dictionaries/${id}`)
export const downloadDictionaryTemplate = () =>
  request.get('/dictionaries/template/download', { responseType: 'blob' }) as Promise<Blob>
export const importFromExcel = (file: File) => {
  const formData = new FormData()
  formData.append('file', file)
  return request.post<DictionaryResponse>('/dictionaries/import/excel', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }) as unknown as Promise<DictionaryResponse>
}
