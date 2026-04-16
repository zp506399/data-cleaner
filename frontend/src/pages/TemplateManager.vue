<template>
  <div class="template-page">
    <div class="page-header">
      <h2>配置模板</h2>
      <el-button type="primary" @click="showCreateDialog = true">
        <el-icon><Plus /></el-icon>
        新建模板
      </el-button>
    </div>

    <el-table :data="templates" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="模板名称" min-width="200" />
      <el-table-column prop="description" label="描述" min-width="240" />
      <el-table-column label="映射数" width="100">
        <template #default="{ row }">
          {{ row.config?.field_mappings?.length ?? row.config?.mappings?.length ?? 0 }}
        </template>
      </el-table-column>
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="handleApply(row)">应用</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-empty v-if="!templates.length && !loading" description="暂无模板，可在清洗配置页保存当前配置为模板" />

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
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import {
  createTemplate,
  deleteTemplate,
  getTemplates,
  type TemplateResponse,
} from '@/api/template'

const templates = ref<TemplateResponse[]>([])
const loading = ref(false)
const showCreateDialog = ref(false)
const templateForm = ref({ name: '', description: '' })

async function fetchTemplates() {
  loading.value = true
  try {
    templates.value = await getTemplates() as TemplateResponse[]
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!templateForm.value.name) {
    ElMessage.warning('请输入模板名称')
    return
  }

  await createTemplate({
    name: templateForm.value.name,
    description: templateForm.value.description,
    config: {},
  })
  showCreateDialog.value = false
  templateForm.value = { name: '', description: '' }
  ElMessage.success('模板创建成功')
  await fetchTemplates()
}

function handleApply(row: TemplateResponse) {
  localStorage.setItem('datascrub_apply_template', JSON.stringify(row))
  ElMessage.success(`模板 "${row.name}" 已加入待应用队列，请前往清洗配置页使用`)
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该模板？', '确认')
  await deleteTemplate(id)
  ElMessage.success('删除成功')
  await fetchTemplates()
}

onMounted(() => {
  fetchTemplates()
})
</script>

<style scoped>
.template-page { padding: 20px; background: #fff; border-radius: 8px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; font-size: 20px; }
</style>
