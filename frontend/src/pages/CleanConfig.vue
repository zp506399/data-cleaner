<template>
  <div class="clean-config-page">
    <el-steps :active="2" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <div class="config-layout">
      <!-- 左侧：字段列表 -->
      <el-card class="field-panel" header="字段列表">
        <div v-for="(field, idx) in fieldMappings" :key="idx" class="field-item"
          :class="{ active: selectedFieldIndex === idx }"
          @click="selectedFieldIndex = idx">
          <div class="field-info">
            <el-tag :type="field.is_core ? 'danger' : 'info'" size="small">
              {{ field.is_core ? '核心' : '非核心' }}
            </el-tag>
            <span class="field-name">{{ field.excel_header }}</span>
          </div>
          <div class="field-actions">
            <el-switch v-model="field.is_core" size="small" active-text="核心" inactive-text="" />
          </div>
        </div>
        <el-button text type="primary" @click="addField" style="margin-top: 8px">
          <el-icon><Plus /></el-icon> 添加字段
        </el-button>
      </el-card>

      <!-- 中间：插件绑定 -->
      <el-card class="plugin-panel" header="插件配置">
        <template v-if="selectedField">
          <div class="selected-field-header">
            <strong>{{ selectedField.excel_header }}</strong>
            <span> → {{ selectedField.db_field }}</span>
          </div>

          <el-form-item label="映射字段" label-width="80px" style="margin-top: 12px">
            <el-input v-model="selectedField.db_field" placeholder="目标数据库字段名" />
          </el-form-item>

          <el-divider>已绑定插件</el-divider>
          <div v-for="(binding, bIdx) in selectedField.plugins" :key="bIdx" class="binding-item">
            <el-tag closable @close="removeBinding(selectedFieldIndex, bIdx)">
              {{ binding.plugin_name }}
            </el-tag>
            <el-switch v-model="binding.is_required" size="small" active-text="必填" style="margin-left: 8px" />
            <el-select v-model="binding.fail_action" size="small" style="width: 100px; margin-left: 8px">
              <el-option label="置空" value="nullify" />
              <el-option label="丢弃" value="discard" />
            </el-select>
          </div>

          <el-button text type="primary" @click="showAddPlugin = true" style="margin-top: 8px">
            <el-icon><Plus /></el-icon> 添加插件
          </el-button>
        </template>
        <el-empty v-else description="请从左侧选择一个字段" />
      </el-card>

      <!-- 右侧：流水线预览 -->
      <el-card class="pipeline-panel" header="流水线预览">
        <div v-for="(field, idx) in fieldMappings" :key="idx" class="pipeline-field">
          <div class="pipeline-field-name">{{ field.excel_header }}</div>
          <div class="pipeline-plugins">
            <el-tag v-for="(p, pIdx) in field.plugins" :key="pIdx" size="small" style="margin: 2px">
              {{ p.plugin_name }}
            </el-tag>
            <el-tag v-if="!field.plugins.length" type="info" size="small">无插件</el-tag>
          </div>
        </div>
      </el-card>
    </div>

    <!-- 底部操作 -->
    <div class="bottom-actions">
      <el-button @click="goBack">上一步</el-button>
      <el-button @click="handleAutoSuggest" :loading="suggesting">智能推荐映射</el-button>
      <el-button type="primary" @click="handleSave" :loading="saving">保存配置并执行</el-button>
    </div>

    <!-- 添加插件对话框 -->
    <el-dialog v-model="showAddPlugin" title="选择插件" width="400px">
      <el-select v-model="selectedPluginName" placeholder="请选择插件" style="width: 100%">
        <el-option v-for="p in pluginStore.plugins" :key="p.name" :label="`${p.name} - ${p.description}`" :value="p.name" />
      </el-select>
      <template #footer>
        <el-button @click="showAddPlugin = false">取消</el-button>
        <el-button type="primary" @click="addBinding">添加</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { usePluginStore } from '@/stores/plugin'
import { saveMappings, autoSuggest, getMappings } from '@/api/mapping'
import { executePipeline } from '@/api/pipeline'
import type { FieldMappingItem, PluginBinding } from '@/types'

const route = useRoute()
const router = useRouter()
const pluginStore = usePluginStore()
const taskId = computed(() => Number(route.params.id))

const fieldMappings = ref<FieldMappingItem[]>([])
const selectedFieldIndex = ref(-1)
const showAddPlugin = ref(false)
const selectedPluginName = ref('')
const saving = ref(false)
const suggesting = ref(false)

const selectedField = computed(() =>
  selectedFieldIndex.value >= 0 ? fieldMappings.value[selectedFieldIndex.value] : null
)

function addField() {
  fieldMappings.value.push({
    excel_header: `字段${fieldMappings.value.length + 1}`,
    db_field: '',
    is_core: false,
    sort_order: fieldMappings.value.length,
    plugins: [],
  })
}

function addBinding() {
  if (!selectedPluginName.value || selectedFieldIndex.value < 0) return
  const binding: PluginBinding = {
    plugin_name: selectedPluginName.value,
    is_required: false,
    fail_action: 'nullify',
    plugin_params: {},
    sort_order: selectedField.value!.plugins.length,
  }
  selectedField.value!.plugins.push(binding)
  showAddPlugin.value = false
  selectedPluginName.value = ''
}

function removeBinding(fieldIdx: number, bindingIdx: number) {
  fieldMappings.value[fieldIdx].plugins.splice(bindingIdx, 1)
}

async function handleAutoSuggest() {
  suggesting.value = true
  try {
    const res = await autoSuggest(taskId.value) as any
    if (res?.mappings) fieldMappings.value = res.mappings
    ElMessage.success('智能推荐完成')
  } finally {
    suggesting.value = false
  }
}

async function handleSave() {
  saving.value = true
  try {
    await saveMappings({
      task_id: taskId.value,
      mappings: fieldMappings.value.map((f, idx) => ({
        ...f,
        sort_order: idx,
        plugins: f.plugins.map((p, pIdx) => ({ ...p, sort_order: pIdx })),
      })),
    })
    await executePipeline(taskId.value)
    ElMessage.success('清洗任务已启动')
    router.push({ name: 'CleanResult', params: { id: taskId.value } })
  } finally {
    saving.value = false
  }
}

function goBack() {
  router.push({ name: 'DataPreview', params: { id: taskId.value } })
}

onMounted(async () => {
  await pluginStore.fetchPlugins()
  try {
    const res = await getMappings(taskId.value) as any
    if (res?.mappings?.length) fieldMappings.value = res.mappings
  } catch { /* no mappings yet */ }
})
</script>

<style scoped>
.clean-config-page { padding: 20px; }
.task-steps { margin-bottom: 20px; background: #fff; padding: 20px; border-radius: 8px; }
.config-layout { display: flex; gap: 16px; min-height: 500px; }
.field-panel { width: 260px; flex-shrink: 0; }
.plugin-panel { flex: 1; }
.pipeline-panel { width: 240px; flex-shrink: 0; }
.field-item { padding: 8px 12px; cursor: pointer; border-radius: 4px; margin-bottom: 4px; display: flex; justify-content: space-between; align-items: center; }
.field-item:hover, .field-item.active { background: #ecf5ff; }
.field-info { display: flex; align-items: center; gap: 8px; }
.field-name { font-size: 14px; }
.selected-field-header { font-size: 16px; }
.binding-item { display: flex; align-items: center; margin-bottom: 8px; }
.pipeline-field { margin-bottom: 12px; padding-bottom: 12px; border-bottom: 1px solid #eee; }
.pipeline-field-name { font-weight: 500; margin-bottom: 4px; }
.pipeline-plugins { display: flex; flex-wrap: wrap; gap: 4px; }
.bottom-actions { margin-top: 20px; text-align: center; }
</style>
