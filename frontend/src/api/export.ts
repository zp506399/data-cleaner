import request from './request'

type ExportPrepareResponse = {
  data_file?: string
  report_file?: string
}

async function downloadExport(filePath: string) {
  return request.get('/export/download', {
    params: { file_path: filePath },
    responseType: 'blob',
  })
}

export const exportExcel = async (taskId: number) => {
  const response = await request.post(`/export/data/${taskId}`) as ExportPrepareResponse
  if (!response?.data_file) {
    throw new Error('未获取到导出文件路径')
  }
  return downloadExport(response.data_file)
}

export const exportReport = async (taskId: number) => {
  const response = await request.post(`/export/report/${taskId}`) as ExportPrepareResponse
  if (!response?.report_file) {
    throw new Error('未获取到报告文件路径')
  }
  return downloadExport(response.report_file)
}
