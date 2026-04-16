<template>
  <div class="datasource-page">
    <el-steps :active="0" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <div class="content-area" v-if="task">
      <el-card v-if="task.source_type === 'excel' || task.source_type === 'csv'">
        <template #header>上传文件</template>
        <el-upload
          drag
          :auto-upload="false"
          :on-change="handleFileChange"
          :limit="1"
          accept=".xlsx,.xlsm,.csv"
        >
          <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
          <div class="el-upload__text">拖拽文件到此处，或 <em>点击上传</em></div>
          <template #tip>
            <div class="el-upload__tip">支持 .xlsx / .xlsm / .csv 格式，最大 50MB</div>
          </template>
        </el-upload>
        <el-button type="primary" @click="handleUpload" :loading="uploading" style="margin-top: 16px">
          上传并解析
        </el-button>
      </el-card>

      <el-card v-else-if="task.source_type === 'database'">
        <template #header>数据库连接配置</template>
        <el-form :model="dbConfig" label-width="120px">
          <el-form-item label="数据库类型">
            <el-select v-model="dbConfig.db_type">
              <el-option label="MySQL" value="mysql" />
              <el-option label="PostgreSQL" value="postgresql" />
            </el-select>
          </el-form-item>
          <el-form-item label="主机地址">
            <el-input v-model="dbConfig.host" placeholder="localhost" />
          </el-form-item>
          <el-form-item label="端口">
            <el-input-number v-model="dbConfig.port" :min="1" :max="65535" />
          </el-form-item>
          <el-form-item label="数据库名">
            <el-input v-model="dbConfig.database" />
          </el-form-item>
          <el-form-item label="用户名">
            <el-input v-model="dbConfig.username" />
          </el-form-item>
          <el-form-item label="密码">
            <el-input v-model="dbConfig.password" type="password" show-password />
          </el-form-item>
          <el-form-item label="查询SQL">
            <el-input v-model="dbConfig.query" type="textarea" :rows="4" placeholder="SELECT * FROM table_name" />
          </el-form-item>
          <el-form-item>
            <el-button @click="handleTestConnection">测试连接</el-button>
            <el-button type="primary" @click="handleDbConnect">连接并导入</el-button>
          </el-form-item>
        </el-form>
      </el-card>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted, computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { UploadFilled } from '@element-plus/icons-vue'
import { useTaskStore } from '@/stores/task'
import { uploadFile, testDbConnection, saveDbConfig } from '@/api/datasource'
import type { DbConnectionConfig } from '@/types'

const route = useRoute()
const router = useRouter()
const taskStore = useTaskStore()
const taskId = computed(() => Number(route.params.id))
const task = computed(() => taskStore.currentTask)
const uploading = ref(false)
const selectedFile = ref<File | null>(null)

const dbConfig = ref<DbConnectionConfig>({
  db_type: 'mysql',
  host: 'localhost',
  port: 3306,
  database: '',
  username: '',
  password: '',
  query: '',
})

function handleFileChange(file: any) {
  selectedFile.value = file.raw
}

async function handleUpload() {
  if (!selectedFile.value) return ElMessage.warning('请先选择文件')
  uploading.value = true
  try {
    await uploadFile(taskId.value, selectedFile.value)
    ElMessage.success('文件上传成功')
    router.push({ name: 'DataPreview', params: { id: taskId.value } })
  } finally {
    uploading.value = false
  }
}

async function handleTestConnection() {
  try {
    await testDbConnection(dbConfig.value)
    ElMessage.success('连接成功')
  } catch { /* handled by interceptor */ }
}

async function handleDbConnect() {
  try {
    // 先测试连接
    await testDbConnection(dbConfig.value)
    // 保存配置到后端
    await saveDbConfig(taskId.value, dbConfig.value)
    ElMessage.success('数据库连接成功')
    router.push({ name: 'DataPreview', params: { id: taskId.value } })
  } catch {
    ElMessage.error('数据库连接失败')
  }
}

onMounted(() => taskStore.fetchTask(taskId.value))
</script>

<style scoped>
.datasource-page {
  padding: 20px;
}
.task-steps {
  margin-bottom: 30px;
  background: #fff;
  padding: 20px;
  border-radius: 8px;
}
.content-area {
  max-width: 700px;
  margin: 0 auto;
}
</style>
