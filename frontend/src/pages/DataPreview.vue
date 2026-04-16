<template>
  <div class="data-preview-page">
    <el-steps :active="1" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <el-card>
      <template #header>
        <div class="card-header">
          <span>数据预览（前 100 行）</span>
          <div>
            <el-button @click="goBack">上一步</el-button>
            <el-button type="primary" @click="goNext">下一步：清洗配置</el-button>
          </div>
        </div>
      </template>

      <el-table :data="previewData" v-loading="loading" stripe border max-height="500" style="width: 100%">
        <el-table-column
          v-for="col in headers"
          :key="col"
          :prop="col"
          :label="col"
          min-width="150"
          show-overflow-tooltip
        />
      </el-table>

      <div class="data-info" v-if="headers.length">
        <el-tag>列数：{{ headers.length }}</el-tag>
        <el-tag type="info" style="margin-left: 8px">预览行数：{{ previewData.length }}</el-tag>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { previewData as fetchPreview } from '@/api/datasource'

const route = useRoute()
const router = useRouter()
const taskId = computed(() => Number(route.params.id))
const loading = ref(false)
const headers = ref<string[]>([])
const previewData = ref<Record<string, any>[]>([])

async function loadPreview() {
  loading.value = true
  try {
    const res = await fetchPreview(taskId.value) as any
    headers.value = res.headers || []
    previewData.value = res.rows || []
  } finally {
    loading.value = false
  }
}

function goBack() {
  router.push({ name: 'DataSource', params: { id: taskId.value } })
}

function goNext() {
  router.push({ name: 'CleanConfig', params: { id: taskId.value } })
}

onMounted(() => loadPreview())
</script>

<style scoped>
.data-preview-page { padding: 20px; }
.task-steps { margin-bottom: 30px; background: #fff; padding: 20px; border-radius: 8px; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.data-info { margin-top: 16px; }
</style>
