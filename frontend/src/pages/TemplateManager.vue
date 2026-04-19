<template>
  <div class="template-page">
    <div class="page-header">
      <h2>配置模板</h2>
    </div>

    <el-table :data="templates" v-loading="loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="模板名称" min-width="200" />
      <el-table-column prop="description" label="描述" min-width="240" />
      <el-table-column label="映射数" width="100">
        <template #default="{ row }">
          {{ row.config?.field_mappings?.length ?? 0 }}
        </template>
      </el-table-column>
      <el-table-column label="派生字段" width="100">
        <template #default="{ row }">
          {{ row.config?.common_fields?.length ?? 0 }}
        </template>
      </el-table-column>
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="260" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="openApplyDialog(row)">应用</el-button>
          <el-button size="small" @click="openEditDialog(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-empty
      v-if="!templates.length && !loading"
      description="暂无模板，请到清洗配置页保存当前配置为模板。"
    />

    <el-dialog v-model="showEditDialog" title="编辑模板" width="500px">
      <el-form :model="templateForm" label-width="100px">
        <el-form-item label="模板名称" required>
          <el-input v-model="templateForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="templateForm.description" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSaveEdit">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showApplyDialog" title="应用模板到任务" width="620px">
      <el-form label-width="100px">
        <el-form-item label="目标任务" required>
          <el-select
            v-model="selectedTaskId"
            placeholder="请选择目标任务"
            filterable
            style="width: 100%"
            @change="handlePreview"
          >
            <el-option
              v-for="task in taskStore.tasks"
              :key="task.id"
              :label="`${task.name}（#${task.id}）`"
              :value="task.id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <el-skeleton v-if="previewLoading" :rows="6" animated />

      <div v-else-if="applyPreview" class="preview-panel">
        <el-alert
          type="info"
          :closable="false"
          show-icon
          :title="`匹配成功 ${applyPreview.matched_headers.length} 个字段`"
        />
        <div class="preview-block">
          <div class="preview-label">匹配字段</div>
          <div class="tag-list">
            <el-tag v-for="header in applyPreview.matched_headers" :key="header" size="small">
              {{ header }}
            </el-tag>
            <span v-if="!applyPreview.matched_headers.length" class="empty-text">无</span>
          </div>
        </div>
        <div class="preview-block">
          <div class="preview-label">模板缺失字段</div>
          <div class="tag-list">
            <el-tag v-for="header in applyPreview.missing_in_source" :key="header" type="warning" size="small">
              {{ header }}
            </el-tag>
            <span v-if="!applyPreview.missing_in_source.length" class="empty-text">无</span>
          </div>
        </div>
        <div class="preview-block">
          <div class="preview-label">新数据源新增字段</div>
          <div class="tag-list">
            <el-tag v-for="header in applyPreview.new_in_source" :key="header" type="success" size="small">
              {{ header }}
            </el-tag>
            <span v-if="!applyPreview.new_in_source.length" class="empty-text">无</span>
          </div>
        </div>
        <div class="preview-summary">
          <span>派生字段将覆盖 {{ applyPreview.applied_common_fields.length }} 项</span>
          <span>ID 策略将覆盖 {{ applyPreview.applied_id_strategies.length }} 项</span>
        </div>
      </div>

      <template #footer>
        <el-button @click="showApplyDialog = false">取消</el-button>
        <el-button type="primary" :disabled="!applyPreview || !selectedTaskId" :loading="applying" @click="handleApply">
          应用模板
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  deleteTemplate,
  getTemplates,
  previewApplyTemplate,
  applyTemplateToTask,
  updateTemplate,
  type TemplateApplyPreview,
  type TemplateResponse,
} from '@/api/template'
import { useTaskStore } from '@/stores/task'

const taskStore = useTaskStore()
const templates = ref<TemplateResponse[]>([])
const loading = ref(false)

const showEditDialog = ref(false)
const editingTemplate = ref<TemplateResponse | null>(null)
const templateForm = ref({ name: '', description: '' })

const showApplyDialog = ref(false)
const applyingTemplate = ref<TemplateResponse | null>(null)
const selectedTaskId = ref<number | null>(null)
const applyPreview = ref<TemplateApplyPreview | null>(null)
const previewLoading = ref(false)
const applying = ref(false)

async function fetchTemplates() {
  loading.value = true
  try {
    templates.value = await getTemplates()
  } finally {
    loading.value = false
  }
}

function openEditDialog(row: TemplateResponse) {
  editingTemplate.value = row
  templateForm.value = {
    name: row.name,
    description: row.description,
  }
  showEditDialog.value = true
}

async function handleSaveEdit() {
  if (!editingTemplate.value) return
  if (!templateForm.value.name.trim()) {
    ElMessage.warning('请输入模板名称')
    return
  }

  await updateTemplate(editingTemplate.value.id, {
    name: templateForm.value.name.trim(),
    description: templateForm.value.description.trim(),
  })

  showEditDialog.value = false
  ElMessage.success('模板已更新')
  await fetchTemplates()
}

function openApplyDialog(row: TemplateResponse) {
  applyingTemplate.value = row
  selectedTaskId.value = null
  applyPreview.value = null
  showApplyDialog.value = true
}

async function handlePreview() {
  if (!applyingTemplate.value || !selectedTaskId.value) return
  previewLoading.value = true
  try {
    applyPreview.value = await previewApplyTemplate(applyingTemplate.value.id, selectedTaskId.value)
  } finally {
    previewLoading.value = false
  }
}

async function handleApply() {
  if (!applyingTemplate.value || !selectedTaskId.value) return
  applying.value = true
  try {
    await applyTemplateToTask(applyingTemplate.value.id, selectedTaskId.value)
    ElMessage.success(`模板 "${applyingTemplate.value.name}" 已应用到任务 #${selectedTaskId.value}`)
    showApplyDialog.value = false
    applyPreview.value = null
  } finally {
    applying.value = false
  }
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该模板吗？', '确认')
  await deleteTemplate(id)
  ElMessage.success('删除成功')
  await fetchTemplates()
}

onMounted(async () => {
  await Promise.all([
    fetchTemplates(),
    taskStore.fetchTasks(),
  ])
})
</script>

<style scoped>
.template-page { padding: 20px; background: #fff; border-radius: 8px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; font-size: 20px; }
.preview-panel { display: flex; flex-direction: column; gap: 12px; }
.preview-block { display: flex; flex-direction: column; gap: 8px; }
.preview-label { font-size: 13px; color: #606266; }
.tag-list { display: flex; gap: 8px; flex-wrap: wrap; }
.empty-text { color: #909399; font-size: 12px; }
.preview-summary {
  display: flex;
  justify-content: space-between;
  color: #606266;
  font-size: 13px;
}
</style>
