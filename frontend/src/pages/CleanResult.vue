<template>
  <div class="clean-result-page">
    <el-steps :active="3" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <el-card header="清洗结果摘要">
      <el-row :gutter="20" v-if="summary">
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
          <el-statistic title="有效率" :value="summary.total ? ((summary.valid_count / summary.total) * 100).toFixed(1) + '%' : '-'" />
        </el-col>
      </el-row>
    </el-card>

    <el-card header="字段置空统计" style="margin-top: 16px" v-if="summary?.field_nullified">
      <el-table :data="nullifiedData" stripe>
        <el-table-column prop="field" label="字段名" />
        <el-table-column prop="count" label="置空次数" />
      </el-table>
    </el-card>

    <div class="bottom-actions" style="margin-top: 20px">
      <el-button @click="goBack">返回配置</el-button>
      <el-button type="primary" @click="goExport">导出结果</el-button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useTaskStore } from '@/stores/task'
import type { ResultSummary } from '@/types'

const route = useRoute()
const router = useRouter()
const taskStore = useTaskStore()
const taskId = computed(() => Number(route.params.id))
const summary = ref<ResultSummary | null>(null)

const nullifiedData = computed(() => {
  if (!summary.value?.field_nullified) return []
  return Object.entries(summary.value.field_nullified).map(([field, count]) => ({ field, count }))
})

async function loadResult() {
  await taskStore.fetchTask(taskId.value)
  if (taskStore.currentTask?.result_summary) {
    summary.value = taskStore.currentTask.result_summary as ResultSummary
  }
}

function goBack() {
  router.push({ name: 'CleanConfig', params: { id: taskId.value } })
}

function goExport() {
  router.push({ name: 'Export', params: { id: taskId.value } })
}

onMounted(() => loadResult())
</script>

<style scoped>
.clean-result-page { padding: 20px; }
.task-steps { margin-bottom: 20px; background: #fff; padding: 20px; border-radius: 8px; }
.bottom-actions { text-align: center; }
</style>
