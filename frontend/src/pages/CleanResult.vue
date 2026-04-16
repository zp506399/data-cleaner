<template>
  <div class="clean-result-page">
    <el-steps :active="3" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <el-card header="执行状态">
      <div class="status-row">
        <el-tag :type="statusTagType">{{ statusLabel }}</el-tag>
        <span class="stage-text">{{ currentStageText }}</span>
      </div>
      <el-progress
        v-if="status === 'running'"
        :percentage="Math.min(progress * 11, 99)"
        style="margin-top: 16px"
      />
      <el-alert
        v-if="status === 'failed'"
        type="error"
        :closable="false"
        show-icon
        :title="failureMessage"
        style="margin-top: 16px"
      />
    </el-card>

    <el-card header="清洗结果摘要" style="margin-top: 16px">
      <el-row v-if="summary" :gutter="20">
        <el-col :span="6">
          <el-statistic title="总行数" :value="summary.total" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="有效行数" :value="summary.valid_count" />
        </el-col>
        <el-col :span="6">
          <el-statistic title="丢弃行数" :value="summary.discarded_count" />
        </el-col>
        <el-col :span="6">
          <el-statistic
            title="有效率"
            :value="summary.total ? `${((summary.valid_count / summary.total) * 100).toFixed(1)}%` : '-'"
          />
        </el-col>
      </el-row>
      <el-empty v-else description="任务执行中，结果会自动刷新" />
    </el-card>

    <el-card header="字段置空统计" style="margin-top: 16px" v-if="nullifiedData.length">
      <el-table :data="nullifiedData" stripe>
        <el-table-column prop="field" label="字段名" />
        <el-table-column prop="count" label="置空次数" />
      </el-table>
    </el-card>

    <div class="bottom-actions" style="margin-top: 20px">
      <el-button @click="goBack">返回配置</el-button>
      <el-button type="primary" @click="goExport" :disabled="status !== 'completed'">导出结果</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { getPipelineStatus } from '@/api/pipeline'
import { useTaskStore } from '@/stores/task'
import type { ResultSummary, TaskStatus } from '@/types'

const route = useRoute()
const router = useRouter()
const taskStore = useTaskStore()
const taskId = computed(() => Number(route.params.id))

const summary = ref<ResultSummary | null>(null)
const status = ref<TaskStatus>('draft')
const progress = ref(0)
const currentStage = ref('')
const failureMessage = ref('任务执行失败')
let timer: number | null = null

const nullifiedData = computed(() => {
  if (!summary.value?.field_nullified) return []
  return Object.entries(summary.value.field_nullified).map(([field, count]) => ({ field, count }))
})

const statusLabel = computed(() => ({
  draft: '草稿',
  running: '执行中',
  completed: '已完成',
  failed: '失败',
}[status.value]))

const statusTagType = computed(() => ({
  draft: 'info',
  running: 'warning',
  completed: 'success',
  failed: 'danger',
}[status.value]))

const currentStageText = computed(() => {
  if (status.value === 'completed') return '清洗完成，可以导出结果'
  if (status.value === 'failed') return '清洗失败，请返回配置检查'
  return currentStage.value || '等待执行'
})

async function loadResult() {
  const response = await getPipelineStatus(taskId.value) as any
  status.value = response.status ?? 'draft'
  progress.value = response.progress ?? 0
  currentStage.value = response.current_stage ?? ''

  if (response.summary) {
    summary.value = response.summary as ResultSummary
    if (response.summary.error) {
      failureMessage.value = response.summary.error
    }
  }

  if (status.value === 'completed' || status.value === 'failed') {
    stopPolling()
    await taskStore.fetchTask(taskId.value)
    if (taskStore.currentTask?.result_summary) {
      summary.value = taskStore.currentTask.result_summary
    }
  }
}

function startPolling() {
  stopPolling()
  timer = window.setInterval(() => {
    loadResult()
  }, 2000)
}

function stopPolling() {
  if (timer !== null) {
    window.clearInterval(timer)
    timer = null
  }
}

function goBack() {
  router.push({ name: 'CleanConfig', params: { id: taskId.value } })
}

function goExport() {
  router.push({ name: 'Export', params: { id: taskId.value } })
}

onMounted(async () => {
  await loadResult()
  if (status.value === 'running' || status.value === 'draft') {
    startPolling()
  }
})

onBeforeUnmount(() => {
  stopPolling()
})
</script>

<style scoped>
.clean-result-page { padding: 20px; }
.task-steps { margin-bottom: 20px; background: #fff; padding: 20px; border-radius: 8px; }
.status-row { display: flex; align-items: center; gap: 12px; }
.stage-text { color: #606266; }
.bottom-actions { text-align: center; }
</style>
