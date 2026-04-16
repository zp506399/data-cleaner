<template>
  <div class="template-page">
    <div class="page-header">
      <h2>配置模板</h2>
      <el-button type="primary" @click="showCreateDialog = true">
        <el-icon><Plus /></el-icon> 新建模板
      </el-button>
    </div>

    <el-table :data="templates" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="模板名称" min-width="200" />
      <el-table-column prop="description" label="描述" min-width="200" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="handleApply(row)">应用</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-empty v-if="!templates.length && !loading" description="暂无模板，可在清洗配置页面保存当前配置为模板" />

    <!-- 新建模板对话框 -->
    <el-dialog v-model="showCreateDialog" title="新建模板" width="500px">
      <el-form :model="templateForm" label-width="100px">
        <el-form-item label="模板名称" required>
          <el-input v-model="templateForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="templateForm.description" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="handleCreate">创建</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import request from '@/api/request'

interface Template {
  id: number
  name: string
  description: string
  config: Record<string, any>
  created_at: string
  updated_at: string
}

const templates = ref<Template[]>([])
const loading = ref(false)
const showCreateDialog = ref(false)
const templateForm = ref({ name: '', description: '' })

async function fetchTemplates() {
  loading.value = true
  try {
    templates.value = await request.get('/templates') as any
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!templateForm.value.name) return ElMessage.warning('请输入模板名称')
  await request.post('/templates', templateForm.value)
  showCreateDialog.value = false
  templateForm.value = { name: '', description: '' }
  ElMessage.success('创建成功')
  fetchTemplates()
}

function handleApply(row: Template) {
  // 将模板配置存储到 localStorage，清洗配置页面会读取
  localStorage.setItem('datascrub_apply_template', JSON.stringify(row))
  ElMessage.success(`模板 "${row.name}" 已应用，请在清洗配置页面查看`)
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该模板？', '确认')
  await request.delete(`/templates/${id}`)
  ElMessage.success('删除成功')
  fetchTemplates()
}

onMounted(() => fetchTemplates())
</script>

<style scoped>
.template-page { padding: 20px; background: #fff; border-radius: 8px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; font-size: 20px; }
</style>
