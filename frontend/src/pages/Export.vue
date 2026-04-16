<template>
  <div class="export-page">
    <el-steps :active="4" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <el-card header="导出清洗结果">
      <el-row :gutter="24">
        <el-col :span="12">
          <el-card shadow="hover" class="export-card" @click="handleExportExcel">
            <el-icon :size="48" color="#67c23a"><Document /></el-icon>
            <h3>导出 Excel</h3>
            <p>下载清洗后的 Excel 文件</p>
          </el-card>
        </el-col>
        <el-col :span="12">
          <el-card shadow="hover" class="export-card" @click="handleExportReport">
            <el-icon :size="48" color="#409eff"><DataAnalysis /></el-icon>
            <h3>导出清洗报告</h3>
            <p>下载包含统计信息的报告</p>
          </el-card>
        </el-col>
      </el-row>
    </el-card>

    <div class="bottom-actions" style="margin-top: 20px; text-align: center">
      <el-button @click="goBack">返回结果</el-button>
      <el-button type="success" @click="goHome">完成，返回任务列表</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Document, DataAnalysis } from '@element-plus/icons-vue'
import { exportExcel, exportReport } from '@/api/export'

const route = useRoute()
const router = useRouter()
const taskId = computed(() => Number(route.params.id))

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  a.click()
  URL.revokeObjectURL(url)
}

async function handleExportExcel() {
  try {
    const blob = await exportExcel(taskId.value) as any
    downloadBlob(blob, `datascrub_result_${taskId.value}.xlsx`)
    ElMessage.success('导出成功')
  } catch { /* handled by interceptor */ }
}

async function handleExportReport() {
  try {
    const blob = await exportReport(taskId.value) as any
    downloadBlob(blob, `datascrub_report_${taskId.value}.xlsx`)
    ElMessage.success('导出成功')
  } catch { /* handled by interceptor */ }
}

function goBack() {
  router.push({ name: 'CleanResult', params: { id: taskId.value } })
}

function goHome() {
  router.push('/tasks')
}
</script>

<style scoped>
.export-page { padding: 20px; }
.task-steps { margin-bottom: 20px; background: #fff; padding: 20px; border-radius: 8px; }
.export-card { text-align: center; cursor: pointer; padding: 20px 0; transition: transform 0.2s; }
.export-card:hover { transform: translateY(-4px); }
.export-card h3 { margin: 12px 0 8px; }
.export-card p { color: #999; margin: 0; }
</style>
