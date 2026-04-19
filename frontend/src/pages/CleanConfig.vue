<template>
  <div class="clean-config-page">
    <el-steps :active="2" align-center class="task-steps">
      <el-step title="数据源接入" />
      <el-step title="数据预览" />
      <el-step title="清洗配置" />
      <el-step title="执行与结果" />
      <el-step title="导出" />
    </el-steps>

    <el-alert
      v-if="activeTemplateName"
      class="template-alert"
      type="success"
      :closable="false"
      show-icon
      :title="`当前任务模板来源：${activeTemplateName}`"
    />

    <div class="config-layout">
      <el-card class="field-panel" header="源字段列表">
        <div
          v-for="(field, idx) in fieldMappings"
          :key="`${field.excel_header}-${idx}`"
          class="field-item"
          :class="{ active: selectedFieldIndex === idx }"
          @click="selectedFieldIndex = idx"
        >
          <div class="field-info">
            <el-tag :type="field.is_core ? 'danger' : 'info'" size="small">
              {{ field.is_core ? '核心' : '普通' }}
            </el-tag>
            <span class="field-name">{{ field.excel_header }}</span>
          </div>
          <el-switch v-model="field.is_core" size="small" />
        </div>

        <div class="field-actions">
          <el-button text type="primary" @click="handleRefreshHeaders">
            <el-icon><Refresh /></el-icon>
            重新生成字段
          </el-button>
          <el-button text type="primary" @click="openDerivedFieldDialog()">
            <el-icon><Plus /></el-icon>
            添加派生字段
          </el-button>
        </div>

        <el-divider>派生字段</el-divider>
        <div v-if="derivedFields.length" class="derived-field-list">
          <div v-for="(field, idx) in derivedFields" :key="`${field.field_name}-${idx}`" class="derived-field-item">
            <div class="derived-field-meta">
              <el-tag type="success" size="small">派生</el-tag>
              <span class="field-name">{{ field.field_name }}</span>
            </div>
            <div class="derived-field-actions">
              <span class="derived-field-type">{{ getDerivedFieldTypeLabel(field.value_type) }}</span>
              <el-button text size="small" @click.stop="openDerivedFieldDialog(idx)">编辑</el-button>
              <el-button text size="small" type="danger" @click.stop="removeDerivedField(idx)">删除</el-button>
            </div>
          </div>
        </div>
        <el-empty v-else description="暂无派生字段" />
      </el-card>

      <el-card class="plugin-panel" header="插件配置">
        <template v-if="selectedField">
          <div class="selected-field-header">
            <strong>{{ selectedField.excel_header }}</strong>
            <span> -> {{ selectedField.db_field || '未映射' }}</span>
          </div>

          <el-form-item label="目标字段" label-width="80px" style="margin-top: 12px">
            <el-input v-model="selectedField.db_field" placeholder="目标数据库字段名" />
          </el-form-item>

          <el-divider>已绑定插件</el-divider>
          <div
            v-for="(binding, bIdx) in selectedField.plugins"
            :key="`${binding.plugin_name}-${bIdx}`"
            class="binding-item"
          >
            <div class="binding-main">
              <el-tag closable @close="removeBinding(selectedFieldIndex, bIdx)">
                {{ binding.plugin_name }}
              </el-tag>
              <el-switch
                v-model="binding.is_required"
                size="small"
                active-text="必填"
                style="margin-left: 8px"
              />
              <el-select
                v-model="binding.fail_action"
                size="small"
                style="width: 110px; margin-left: 8px"
              >
                <el-option label="置空" value="nullify" />
                <el-option label="丢弃" value="discard" />
              </el-select>
              <el-button
                text
                type="primary"
                size="small"
                style="margin-left: 8px"
                @click="openPluginConfig(selectedFieldIndex, bIdx)"
              >
                配置
              </el-button>
            </div>
            <div v-if="pluginConfigSummary(binding)" class="binding-summary">
              {{ pluginConfigSummary(binding) }}
            </div>
          </div>

          <el-button text type="primary" @click="showAddPlugin = true" style="margin-top: 8px">
            <el-icon><Plus /></el-icon>
            添加插件
          </el-button>
        </template>
        <el-empty v-else description="请从左侧选择一个源字段" />
      </el-card>

      <el-card class="pipeline-panel" header="流水线预览">
        <div
          v-for="(field, idx) in fieldMappings"
          :key="`${field.excel_header}-${idx}`"
          class="pipeline-field"
        >
          <div class="pipeline-field-name">{{ field.excel_header }}</div>
          <div class="pipeline-plugins">
            <el-tag v-for="(plugin, pIdx) in field.plugins" :key="pIdx" size="small">
              {{ plugin.plugin_name }}
            </el-tag>
            <el-tag v-if="!field.plugins.length" type="info" size="small">无插件</el-tag>
          </div>
        </div>

        <el-divider>派生字段输出</el-divider>
        <div v-if="derivedFields.length" class="pipeline-derived-list">
          <div v-for="field in derivedFields" :key="field.field_name" class="pipeline-derived-item">
            <span>{{ field.field_name }}</span>
            <el-tag size="small" type="success">{{ getDerivedFieldTypeLabel(field.value_type) }}</el-tag>
          </div>
        </div>
        <el-empty v-else description="未配置派生字段" />
      </el-card>

      <el-card class="dedup-panel" header="去重配置">
        <el-form :model="dedupConfig" label-width="80px">
          <el-form-item label="启用去重">
            <el-switch v-model="dedupConfig.enabled" />
          </el-form-item>

          <template v-if="dedupConfig.enabled">
            <el-form-item label="去重字段">
              <el-select
                v-model="dedupConfig.key_fields"
                multiple
                filterable
                placeholder="选择用于去重的字段"
                style="width: 100%"
              >
                <el-option
                  v-for="field in fieldMappings"
                  :key="field.excel_header"
                  :label="field.excel_header"
                  :value="field.excel_header"
                />
              </el-select>
              <div class="dedup-field-hint">留空表示使用全部字段组合去重</div>
            </el-form-item>

            <el-form-item label="去重策略">
              <el-radio-group v-model="dedupConfig.strategy">
                <el-radio value="keep_first">保留第一条</el-radio>
                <el-radio value="keep_last">保留最后一条</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item label="空键处理">
              <el-radio-group v-model="dedupConfig.null_key_action">
                <el-radio value="keep">保留</el-radio>
                <el-radio value="discard">丢弃</el-radio>
              </el-radio-group>
            </el-form-item>
          </template>
        </el-form>
      </el-card>
    </div>

    <div class="bottom-actions">
      <el-button @click="goBack">上一步</el-button>
      <el-button @click="showApplyTemplateDialog = true">应用模板</el-button>
      <el-button @click="showTemplateDialog = true">保存为模板</el-button>
      <el-button @click="handleAutoSuggest" :loading="suggesting">智能推荐映射</el-button>
      <el-button type="primary" @click="handleSave" :loading="saving">保存配置并执行</el-button>
    </div>

    <el-dialog v-model="showAddPlugin" title="选择插件" width="400px">
      <el-select v-model="selectedPluginName" placeholder="请选择插件" style="width: 100%">
        <el-option
          v-for="plugin in pluginStore.plugins"
          :key="plugin.name"
          :label="`${plugin.name} - ${plugin.description}`"
          :value="plugin.name"
        />
      </el-select>
      <template #footer>
        <el-button @click="showAddPlugin = false">取消</el-button>
        <el-button type="primary" @click="addBinding">添加</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="showPluginConfigDialog"
      :title="currentBinding ? `配置插件：${currentBinding.plugin_name}` : '配置插件'"
      width="560px"
    >
      <div v-if="currentPluginMeta" class="plugin-help-panel">
        <div class="plugin-help-header">
          <div>
            <div class="plugin-help-title">配置说明</div>
            <div class="plugin-help-description">{{ currentPluginMeta.description }}</div>
          </div>
        </div>

        <div v-if="pluginParamDocs.length" class="plugin-help-list">
          <div v-for="item in pluginParamDocs" :key="item.key" class="plugin-help-item">
            <el-tooltip placement="top-start" :width="320">
              <template #content>
                <div class="plugin-tooltip-content">
                  <div><strong>参数：</strong>{{ item.key }}</div>
                  <div><strong>类型：</strong>{{ item.typeLabel }}</div>
                  <div><strong>必填：</strong>{{ item.required ? '是' : '否' }}</div>
                  <div><strong>说明：</strong>{{ item.description || '暂无说明' }}</div>
                  <div v-if="item.defaultText"><strong>默认值：</strong>{{ item.defaultText }}</div>
                  <div v-if="item.enumText"><strong>可选值：</strong>{{ item.enumText }}</div>
                </div>
              </template>
              <div class="plugin-help-name">
                <span>{{ item.key }}</span>
                <el-icon><QuestionFilled /></el-icon>
              </div>
            </el-tooltip>

            <div class="plugin-help-actions">
              <el-tag size="small" effect="plain" :type="item.required ? 'danger' : 'info'">
                {{ item.required ? '必填' : '可选' }}
              </el-tag>
              <el-button text type="primary" size="small" @click="fillPluginParam(item.key)">
                填入
              </el-button>
            </div>
          </div>
        </div>

        <el-empty v-else description="当前插件没有额外参数，可直接保存" :image-size="50" />
      </div>

      <template v-if="currentBinding?.plugin_name === 'dict_transform'">
        <el-form label-width="100px">
          <el-form-item label="选择字典" required>
            <el-select
              v-model="dictPluginForm.dictionary_id"
              placeholder="请选择字典"
              style="width: 100%"
              filterable
            >
              <el-option
                v-for="item in dictionaryStore.dictionaries"
                :key="item.id"
                :label="`${item.name}（${item.group_name}）`"
                :value="item.id"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="匹配方式">
            <el-select v-model="dictPluginForm.match_mode" style="width: 100%">
              <el-option label="精确匹配" value="exact" />
              <el-option label="模糊匹配" value="fuzzy" />
              <el-option label="前缀匹配" value="prefix" />
            </el-select>
          </el-form-item>

          <el-form-item label="默认值">
            <el-input v-model="dictPluginForm.default_value" placeholder="未命中时返回，留空表示校验失败" />
          </el-form-item>

          <el-form-item label="区分大小写">
            <el-switch v-model="dictPluginForm.case_sensitive" />
          </el-form-item>

          <el-alert
            v-if="selectedDictionary"
            type="info"
            :closable="false"
            show-icon
            :title="`当前字典可用映射 ${dictionaryMappingCount} 条`"
          />
        </el-form>
      </template>

      <template v-else>
        <el-alert
          type="info"
          :closable="false"
          show-icon
          title="当前插件使用通用 JSON 参数编辑"
          style="margin-bottom: 12px"
        />
        <el-input
          v-model="rawPluginParams"
          type="textarea"
          :rows="10"
          placeholder="请输入 JSON 格式插件参数"
        />
      </template>

      <template #footer>
        <el-button @click="showPluginConfigDialog = false">取消</el-button>
        <el-button type="primary" @click="savePluginConfig">保存参数</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showTemplateDialog" title="保存为模板" width="460px">
      <el-form :model="templateForm" label-width="90px">
        <el-form-item label="模板名称" required>
          <el-input v-model="templateForm.name" maxlength="50" />
        </el-form-item>
        <el-form-item label="模板说明">
          <el-input v-model="templateForm.description" type="textarea" :rows="3" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showTemplateDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSaveTemplate" :loading="savingTemplate">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showApplyTemplateDialog" title="应用模板" width="620px">
      <el-form label-width="90px">
        <el-form-item label="选择模板" required>
          <el-select
            v-model="selectedTemplateId"
            placeholder="请选择模板"
            style="width: 100%"
            filterable
            @change="handlePreviewTemplate"
          >
            <el-option
              v-for="template in templates"
              :key="template.id"
              :label="template.name"
              :value="template.id"
            />
          </el-select>
        </el-form-item>
      </el-form>

      <el-skeleton v-if="templatePreviewLoading" :rows="6" animated />

      <div v-else-if="templateApplyPreview" class="preview-panel">
        <el-alert
          type="info"
          :closable="false"
          show-icon
          :title="`匹配成功 ${templateApplyPreview.matched_headers.length} 个字段`"
        />
        <div class="preview-block">
          <div class="preview-label">匹配字段</div>
          <div class="tag-list">
            <el-tag v-for="header in templateApplyPreview.matched_headers" :key="header" size="small">
              {{ header }}
            </el-tag>
            <span v-if="!templateApplyPreview.matched_headers.length" class="empty-text">无</span>
          </div>
        </div>
        <div class="preview-block">
          <div class="preview-label">模板缺失字段</div>
          <div class="tag-list">
            <el-tag v-for="header in templateApplyPreview.missing_in_source" :key="header" type="warning" size="small">
              {{ header }}
            </el-tag>
            <span v-if="!templateApplyPreview.missing_in_source.length" class="empty-text">无</span>
          </div>
        </div>
        <div class="preview-block">
          <div class="preview-label">新数据源新增字段</div>
          <div class="tag-list">
            <el-tag v-for="header in templateApplyPreview.new_in_source" :key="header" type="success" size="small">
              {{ header }}
            </el-tag>
            <span v-if="!templateApplyPreview.new_in_source.length" class="empty-text">无</span>
          </div>
        </div>
        <div class="preview-summary">
          <span>派生字段将覆盖 {{ templateApplyPreview.applied_common_fields.length }} 项</span>
          <span>ID 策略将覆盖 {{ templateApplyPreview.applied_id_strategies.length }} 项</span>
        </div>
      </div>

      <template #footer>
        <el-button @click="showApplyTemplateDialog = false">取消</el-button>
        <el-button
          type="primary"
          :disabled="!templateApplyPreview || !selectedTemplateId"
          :loading="templateApplying"
          @click="handleApplyTemplate"
        >
          应用模板
        </el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="showDerivedFieldDialog"
      :title="editingDerivedIndex >= 0 ? '编辑派生字段' : '添加派生字段'"
      width="520px"
    >
      <el-form :model="derivedFieldForm" label-width="100px">
        <el-form-item label="字段名" required>
          <el-input v-model="derivedFieldForm.field_name" placeholder="例如：created_time / batch_id / data_source" />
        </el-form-item>
        <el-form-item label="默认值类型" required>
          <el-select v-model="derivedFieldForm.value_type" style="width: 100%">
            <el-option label="当前时间" value="timestamp" />
            <el-option label="数据来源" value="data_source" />
            <el-option label="任务ID" value="task_id" />
            <el-option label="批次ID（整批相同）" value="batch_id" />
            <el-option label="记录ID（每行唯一）" value="row_uuid" />
            <el-option label="固定文本" value="text" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="derivedFieldForm.value_type === 'text'" label="默认值" required>
          <el-input v-model="derivedFieldForm.value" placeholder="请输入固定文本值" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDerivedFieldDialog = false">取消</el-button>
        <el-button type="primary" @click="saveDerivedField">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { Plus, QuestionFilled, Refresh } from '@element-plus/icons-vue'
import { saveMappings, autoSuggest, getMappings } from '@/api/mapping'
import { executePipeline } from '@/api/pipeline'
import {
  applyTemplateToTask,
  createTemplate,
  getTemplates,
  previewApplyTemplate,
  type TemplateApplyPreview,
  type TemplateResponse,
} from '@/api/template'
import { useDictionaryStore } from '@/stores/dictionary'
import { usePluginStore } from '@/stores/plugin'
import { useTaskStore } from '@/stores/task'
import type { FieldMappingItem, PluginBinding, TaskResponse } from '@/types'

type DerivedFieldValueType =
  | 'timestamp'
  | 'data_source'
  | 'task_id'
  | 'batch_id'
  | 'row_uuid'
  | 'text'

type DerivedFieldConfig = {
  field_name: string
  value_type: DerivedFieldValueType
  value: string
}

const route = useRoute()
const router = useRouter()
const pluginStore = usePluginStore()
const taskStore = useTaskStore()
const dictionaryStore = useDictionaryStore()
const taskId = computed(() => Number(route.params.id))

const fieldMappings = ref<FieldMappingItem[]>([])
const derivedFields = ref<DerivedFieldConfig[]>([])
const selectedFieldIndex = ref(-1)
const showAddPlugin = ref(false)
const selectedPluginName = ref('')
const saving = ref(false)
const suggesting = ref(false)
const showTemplateDialog = ref(false)
const savingTemplate = ref(false)
const activeTemplateName = ref('')
const templateForm = ref({ name: '', description: '' })
const templates = ref<TemplateResponse[]>([])
const showApplyTemplateDialog = ref(false)
const selectedTemplateId = ref<number | null>(null)
const templateApplyPreview = ref<TemplateApplyPreview | null>(null)
const templatePreviewLoading = ref(false)
const templateApplying = ref(false)

const dedupConfig = ref({
  enabled: false,
  key_fields: [] as string[],
  strategy: 'keep_first' as 'keep_first' | 'keep_last',
  null_key_action: 'keep' as 'keep' | 'discard',
})

const showPluginConfigDialog = ref(false)
const configuringFieldIndex = ref(-1)
const configuringBindingIndex = ref(-1)
const rawPluginParams = ref('{}')
const dictPluginForm = ref({
  dictionary_id: undefined as number | undefined,
  match_mode: 'exact',
  default_value: '',
  case_sensitive: true,
})

const showDerivedFieldDialog = ref(false)
const editingDerivedIndex = ref(-1)
const derivedFieldForm = ref<DerivedFieldConfig>({
  field_name: '',
  value_type: 'timestamp',
  value: '',
})

const selectedField = computed(() =>
  selectedFieldIndex.value >= 0 ? fieldMappings.value[selectedFieldIndex.value] : null
)

const currentBinding = computed(() => {
  if (configuringFieldIndex.value < 0 || configuringBindingIndex.value < 0) return null
  return fieldMappings.value[configuringFieldIndex.value]?.plugins?.[configuringBindingIndex.value] ?? null
})

const currentPluginMeta = computed(() => (
  currentBinding.value ? getPluginMeta(currentBinding.value.plugin_name) : null
))

const pluginParamDocs = computed(() => {
  const schema = currentPluginMeta.value?.params_schema
  if (!schema || typeof schema !== 'object') {
    return [] as Array<{
      key: string
      description: string
      required: boolean
      defaultValue: any
      defaultText: string
      enumText: string
      typeLabel: string
      schema: Record<string, any>
    }>
  }

  const properties = (
    schema.properties && typeof schema.properties === 'object'
      ? schema.properties
      : {}
  ) as Record<string, any>
  const requiredSet = new Set(Array.isArray(schema.required) ? schema.required : [])

  return Object.entries(properties).map(([key, item]) => {
    const propertySchema = (item && typeof item === 'object' ? item : {}) as Record<string, any>
    const defaultValue = Object.prototype.hasOwnProperty.call(propertySchema, 'default')
      ? propertySchema.default
      : undefined

    return {
      key,
      description: String(propertySchema.description ?? ''),
      required: requiredSet.has(key),
      defaultValue,
      defaultText: defaultValue === undefined ? '' : formatSchemaValue(defaultValue),
      enumText: Array.isArray(propertySchema.enum)
        ? propertySchema.enum.map((value: any) => formatSchemaValue(value)).join(' / ')
        : '',
      typeLabel: getSchemaTypeLabel(propertySchema),
      schema: propertySchema,
    }
  })
})

const selectedDictionary = computed(() => (
  dictionaryStore.dictionaries.find((item) => item.id === dictPluginForm.value.dictionary_id) ?? null
))

const dictionaryMappingCount = computed(() =>
  (selectedDictionary.value?.values ?? []).filter((item) => item?.label).length
)

function normalizeMappings(list: any[] = []): FieldMappingItem[] {
  return list.map((item, index) => ({
    id: item.id,
    excel_header: item.excel_header || `字段${index + 1}`,
    db_field: item.db_field || '',
    is_core: Boolean(item.is_core),
    sort_order: item.sort_order ?? index,
    plugins: (item.plugins ?? item.plugin_bindings ?? []).map((plugin: any, pluginIndex: number) => ({
      id: plugin.id,
      plugin_name: plugin.plugin_name,
      is_required: Boolean(plugin.is_required),
      fail_action: plugin.fail_action ?? 'nullify',
      plugin_params: plugin.plugin_params ?? {},
      sort_order: plugin.sort_order ?? pluginIndex,
    })),
  }))
}

function normalizeDerivedFields(list: any[] = []): DerivedFieldConfig[] {
  return list
    .map((item) => ({
      field_name: String(item?.field_name ?? '').trim(),
      value_type: (item?.value_type ?? 'text') as DerivedFieldValueType,
      value: String(item?.value ?? ''),
    }))
    .filter((item) => item.field_name)
}

function getPluginMeta(name: string) {
  return pluginStore.plugins.find((item) => item.name === name) ?? null
}

function formatSchemaValue(value: any) {
  if (typeof value === 'string') return value === '' ? '空字符串' : value
  if (value === null) return 'null'
  if (value === undefined) return ''
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function getSchemaTypeLabel(schema: Record<string, any>) {
  if (Array.isArray(schema.enum) && schema.enum.length) {
    return `枚举(${schema.enum.length})`
  }

  if (schema.type === 'array') {
    const itemType = schema.items?.type
    return itemType ? `数组<${itemType}>` : '数组'
  }

  const typeMap: Record<string, string> = {
    string: '文本',
    integer: '整数',
    number: '数字',
    boolean: '布尔',
    object: '对象',
    array: '数组',
  }

  return typeMap[schema.type] ?? '未指定'
}

function buildParamSampleValue(schema: Record<string, any>) {
  if (Object.prototype.hasOwnProperty.call(schema, 'default')) {
    return schema.default
  }

  if (Array.isArray(schema.enum) && schema.enum.length) {
    return schema.enum[0]
  }

  switch (schema.type) {
    case 'string':
      return ''
    case 'integer':
    case 'number':
      return 0
    case 'boolean':
      return false
    case 'array':
      return []
    case 'object':
      return {}
    default:
      return ''
  }
}

function getDerivedFieldTypeLabel(valueType: DerivedFieldValueType) {
  const labels: Record<DerivedFieldValueType, string> = {
    timestamp: '当前时间',
    data_source: '数据来源',
    task_id: '任务ID',
    batch_id: '批次ID',
    row_uuid: '记录ID',
    text: '固定文本',
  }
  return labels[valueType]
}

function getCleanConfig(task: TaskResponse | null) {
  return ((task?.source_config as any)?.clean_config ?? {}) as Record<string, any>
}

function buildTaskSourceConfig(task: TaskResponse | null) {
  const currentSourceConfig = { ...(task?.source_config ?? {}) }
  const currentCleanConfig = { ...getCleanConfig(task) }
  return {
    ...currentSourceConfig,
    clean_config: {
      ...currentCleanConfig,
      common_fields: derivedFields.value.map((field) => ({ ...field })),
      dedup_config: dedupConfig.value,
    },
  }
}

async function fetchTemplates() {
  templates.value = await getTemplates()
}

async function ensureDictionariesLoaded() {
  if (!dictionaryStore.dictionaries.length) {
    await dictionaryStore.fetchDictionaries()
  }
}

async function loadMappings() {
  try {
    const response = await getMappings(taskId.value) as any
    const mappings = normalizeMappings(response?.mappings ?? response ?? [])
    if (mappings.length) {
      fieldMappings.value = mappings
      selectedFieldIndex.value = 0
      return true
    }
  } catch {
    fieldMappings.value = []
  }
  return false
}

async function handleAutoSuggest(showSuccess = true) {
  suggesting.value = true
  try {
    const response = await autoSuggest(taskId.value) as any
    const mappings = normalizeMappings(response?.mappings ?? [])
    if (mappings.length) {
      fieldMappings.value = mappings
      selectedFieldIndex.value = 0
    }
    if (showSuccess) {
      ElMessage.success('智能推荐完成')
    }
    return mappings.length > 0
  } finally {
    suggesting.value = false
  }
}

async function handleRefreshHeaders() {
  await handleAutoSuggest(true)
}

async function addBinding() {
  if (!selectedPluginName.value || selectedFieldIndex.value < 0) return

  const binding: PluginBinding = {
    plugin_name: selectedPluginName.value,
    is_required: false,
    fail_action: 'nullify',
    plugin_params: {},
    sort_order: selectedField.value?.plugins.length ?? 0,
  }

  const fieldIndex = selectedFieldIndex.value
  const bindingIndex = selectedField.value?.plugins.length ?? 0
  selectedField.value?.plugins.push(binding)
  showAddPlugin.value = false

  const pluginMeta = getPluginMeta(selectedPluginName.value)
  const needsConfig = selectedPluginName.value === 'dict_transform'
    || Boolean(pluginMeta?.params_schema && Object.keys(pluginMeta.params_schema).length)

  selectedPluginName.value = ''

  if (needsConfig) {
    await openPluginConfig(fieldIndex, bindingIndex)
  }
}

function removeBinding(fieldIdx: number, bindingIdx: number) {
  fieldMappings.value[fieldIdx].plugins.splice(bindingIdx, 1)
}

async function openPluginConfig(fieldIdx: number, bindingIdx: number) {
  configuringFieldIndex.value = fieldIdx
  configuringBindingIndex.value = bindingIdx

  const binding = fieldMappings.value[fieldIdx]?.plugins?.[bindingIdx]
  if (!binding) return

  if (binding.plugin_name === 'dict_transform') {
    await ensureDictionariesLoaded()
    dictPluginForm.value = {
      dictionary_id: binding.plugin_params?.dictionary_id,
      match_mode: binding.plugin_params?.match_mode ?? 'exact',
      default_value: binding.plugin_params?.default_value ?? '',
      case_sensitive: binding.plugin_params?.case_sensitive ?? true,
    }
  } else {
    rawPluginParams.value = JSON.stringify(binding.plugin_params ?? {}, null, 2)
  }

  showPluginConfigDialog.value = true
}

function buildDictionaryMapping() {
  if (!selectedDictionary.value) return {}

  return Object.fromEntries(
    (selectedDictionary.value.values ?? [])
      .filter((item) => item?.label)
      .map((item) => [String(item.label), item.code])
  )
}

function fillPluginParam(paramKey: string) {
  const doc = pluginParamDocs.value.find((item) => item.key === paramKey)
  if (!doc || !currentBinding.value) return

  if (currentBinding.value.plugin_name === 'dict_transform') {
    if (paramKey === 'mapping') {
      ElMessage.info('字典映射会在选择字典后自动生成，无需手动填写')
      return
    }

    const nextValue = buildParamSampleValue(doc.schema)
    switch (paramKey) {
      case 'match_mode':
        dictPluginForm.value.match_mode = String(nextValue || 'exact')
        break
      case 'default_value':
        dictPluginForm.value.default_value = nextValue == null ? '' : String(nextValue)
        break
      case 'case_sensitive':
        dictPluginForm.value.case_sensitive = Boolean(nextValue)
        break
      default:
        ElMessage.info('当前参数请通过表单直接配置')
        return
    }

    ElMessage.success(`已填入参数：${paramKey}`)
    return
  }

  let params: Record<string, any> = {}
  const raw = rawPluginParams.value.trim()
  if (raw) {
    try {
      const parsed = JSON.parse(raw)
      if (typeof parsed !== 'object' || parsed === null || Array.isArray(parsed)) {
        ElMessage.warning('当前 JSON 必须是对象，才能自动填入参数')
        return
      }
      params = parsed
    } catch {
      ElMessage.warning('当前 JSON 格式不正确，请先修正后再使用一键填入')
      return
    }
  }

  params[paramKey] = buildParamSampleValue(doc.schema)
  rawPluginParams.value = JSON.stringify(params, null, 2)
  ElMessage.success(`已填入参数：${paramKey}`)
}

function savePluginConfig() {
  if (!currentBinding.value) return

  if (currentBinding.value.plugin_name === 'dict_transform') {
    if (!dictPluginForm.value.dictionary_id) {
      ElMessage.warning('请选择字典')
      return
    }

    const mapping = buildDictionaryMapping()
    if (!Object.keys(mapping).length) {
      ElMessage.warning('当前字典没有可用的值映射')
      return
    }

    currentBinding.value.plugin_params = {
      dictionary_id: dictPluginForm.value.dictionary_id,
      dictionary_name: selectedDictionary.value?.name,
      mapping,
      match_mode: dictPluginForm.value.match_mode,
      case_sensitive: dictPluginForm.value.case_sensitive,
      ...(dictPluginForm.value.default_value !== ''
        ? { default_value: dictPluginForm.value.default_value }
        : {}),
    }
  } else {
    try {
      const parsed = rawPluginParams.value.trim() ? JSON.parse(rawPluginParams.value) : {}
      if (typeof parsed !== 'object' || Array.isArray(parsed) || parsed === null) {
        ElMessage.warning('插件参数必须是 JSON 对象')
        return
      }
      currentBinding.value.plugin_params = parsed
    } catch {
      ElMessage.warning('JSON 格式不正确，请检查后再保存')
      return
    }
  }

  showPluginConfigDialog.value = false
  ElMessage.success('插件参数已保存')
}

function pluginConfigSummary(binding: PluginBinding) {
  if (binding.plugin_name === 'dict_transform') {
    const dictName = binding.plugin_params?.dictionary_name
    if (dictName) {
      return `字典：${dictName}`
    }
    return '未配置字典'
  }

  const keys = Object.keys(binding.plugin_params ?? {})
  return keys.length ? `已配置 ${keys.length} 个参数` : ''
}

function openDerivedFieldDialog(index = -1) {
  editingDerivedIndex.value = index
  if (index >= 0) {
    derivedFieldForm.value = { ...derivedFields.value[index] }
  } else {
    derivedFieldForm.value = {
      field_name: '',
      value_type: 'timestamp',
      value: '',
    }
  }
  showDerivedFieldDialog.value = true
}

function saveDerivedField() {
  const fieldName = derivedFieldForm.value.field_name.trim()
  if (!fieldName) {
    ElMessage.warning('请输入字段名')
    return
  }

  if (derivedFieldForm.value.value_type === 'text' && !derivedFieldForm.value.value.trim()) {
    ElMessage.warning('固定文本类型需要填写默认值')
    return
  }

  const duplicateIndex = derivedFields.value.findIndex((item, index) => (
    item.field_name === fieldName && index !== editingDerivedIndex.value
  ))
  if (duplicateIndex >= 0) {
    ElMessage.warning(`字段名重复：${fieldName}`)
    return
  }

  const nextField: DerivedFieldConfig = {
    field_name: fieldName,
    value_type: derivedFieldForm.value.value_type,
    value: derivedFieldForm.value.value_type === 'text'
      ? derivedFieldForm.value.value.trim()
      : '',
  }

  if (editingDerivedIndex.value >= 0) {
    derivedFields.value.splice(editingDerivedIndex.value, 1, nextField)
  } else {
    derivedFields.value.push(nextField)
  }

  showDerivedFieldDialog.value = false
}

function removeDerivedField(index: number) {
  derivedFields.value.splice(index, 1)
}

async function handleSaveTemplate() {
  if (!templateForm.value.name.trim()) {
    ElMessage.warning('请输入模板名称')
    return
  }

  savingTemplate.value = true
  try {
    const cleanConfig = getCleanConfig(taskStore.currentTask)
    const template = await createTemplate({
      name: templateForm.value.name.trim(),
      description: templateForm.value.description.trim(),
      config: {
        schema_version: 2,
        field_mappings: fieldMappings.value,
        common_fields: derivedFields.value,
        id_strategies: cleanConfig.id_strategies ?? [],
      },
    })

    activeTemplateName.value = template.name
    await taskStore.updateCurrentTask(taskId.value, { template_id: template.id })
    await fetchTemplates()
    showTemplateDialog.value = false
    templateForm.value = { name: '', description: '' }
    ElMessage.success('模板已保存')
  } finally {
    savingTemplate.value = false
  }
}

async function handlePreviewTemplate() {
  if (!selectedTemplateId.value) return
  templatePreviewLoading.value = true
  try {
    templateApplyPreview.value = await previewApplyTemplate(selectedTemplateId.value, taskId.value)
  } finally {
    templatePreviewLoading.value = false
  }
}

async function handleApplyTemplate() {
  if (!selectedTemplateId.value) return
  templateApplying.value = true
  try {
    const result = await applyTemplateToTask(selectedTemplateId.value, taskId.value)
    await Promise.all([
      taskStore.fetchTask(taskId.value),
      loadMappings(),
      fetchTemplates(),
    ])
    derivedFields.value = normalizeDerivedFields(
      getCleanConfig(taskStore.currentTask).common_fields ?? []
    )
    activeTemplateName.value = result.template_name
    showApplyTemplateDialog.value = false
    templateApplyPreview.value = null
    selectedTemplateId.value = null
    ElMessage.success(`模板 "${result.template_name}" 已应用`)
  } finally {
    templateApplying.value = false
  }
}

async function handleSave() {
  saving.value = true
  try {
    await taskStore.updateCurrentTask(taskId.value, {
      source_config: buildTaskSourceConfig(taskStore.currentTask),
    })

    await saveMappings(
      taskId.value,
      fieldMappings.value.map((field, index) => ({
        excel_header: field.excel_header,
        db_field: field.db_field,
        is_core: field.is_core,
        sort_order: index,
        plugins: field.plugins.map((plugin, pluginIndex) => ({
          plugin_name: plugin.plugin_name,
          is_required: plugin.is_required,
          fail_action: plugin.fail_action,
          plugin_params: plugin.plugin_params ?? {},
          sort_order: pluginIndex,
        })),
      }))
    )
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
  await Promise.all([
    pluginStore.fetchPlugins(),
    taskStore.fetchTask(taskId.value),
    dictionaryStore.fetchDictionaries(),
    fetchTemplates(),
  ])

  derivedFields.value = normalizeDerivedFields(
    getCleanConfig(taskStore.currentTask).common_fields ?? []
  )

  const cleanConfig = getCleanConfig(taskStore.currentTask)
  dedupConfig.value = cleanConfig.dedup_config ?? {
    enabled: false,
    key_fields: [],
    strategy: 'keep_first',
    null_key_action: 'keep',
  }

  const hasMappings = await loadMappings()
  if (!hasMappings) {
    await handleAutoSuggest(false)
  }

  if (taskStore.currentTask?.template_id) {
    const activeTemplate = templates.value.find((item) => item.id === taskStore.currentTask?.template_id)
    activeTemplateName.value = activeTemplate?.name ?? `模板 #${taskStore.currentTask.template_id}`
  }
})
</script>

<style scoped>
.clean-config-page { padding: 20px; }
.task-steps { margin-bottom: 20px; background: #fff; padding: 20px; border-radius: 8px; }
.template-alert { margin-bottom: 16px; }
.config-layout { display: flex; gap: 16px; min-height: 500px; }
.field-panel { width: 300px; flex-shrink: 0; }
.plugin-panel { flex: 1; }
.pipeline-panel { width: 260px; flex-shrink: 0; }
.dedup-panel { width: 280px; flex-shrink: 0; }
.dedup-field-hint { font-size: 12px; color: #909399; margin-top: 4px; }
.field-item,
.derived-field-item {
  padding: 8px 12px;
  border-radius: 4px;
  margin-bottom: 4px;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.field-item { cursor: pointer; }
.field-item:hover,
.field-item.active { background: #ecf5ff; }
.field-info,
.derived-field-meta { display: flex; align-items: center; gap: 8px; }
.field-name { font-size: 14px; word-break: break-all; }
.field-actions {
  display: flex;
  justify-content: space-between;
  margin-top: 8px;
}
.derived-field-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.derived-field-item {
  background: #f6ffed;
  border: 1px solid #d9f7be;
}
.derived-field-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #909399;
  font-size: 12px;
}
.selected-field-header { font-size: 16px; }
.binding-item {
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-bottom: 10px;
  padding: 8px 0;
  border-bottom: 1px dashed #ebeef5;
}
.binding-main { display: flex; align-items: center; flex-wrap: wrap; }
.binding-summary { color: #909399; font-size: 12px; }
.plugin-help-panel {
  margin-bottom: 16px;
  padding: 12px;
  border-radius: 8px;
  background: #f8fbff;
  border: 1px solid #d9ecff;
}
.plugin-help-header {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}
.plugin-help-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}
.plugin-help-description {
  margin-top: 4px;
  font-size: 12px;
  color: #606266;
}
.plugin-help-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.plugin-help-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  padding: 8px 10px;
  border-radius: 6px;
  background: #fff;
}
.plugin-help-name {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: #409eff;
  cursor: help;
}
.plugin-help-actions {
  display: flex;
  align-items: center;
  gap: 8px;
}
.plugin-tooltip-content {
  display: flex;
  flex-direction: column;
  gap: 4px;
  line-height: 1.5;
}
.pipeline-field { margin-bottom: 12px; padding-bottom: 12px; border-bottom: 1px solid #eee; }
.pipeline-field-name { font-weight: 500; margin-bottom: 4px; }
.pipeline-plugins { display: flex; flex-wrap: wrap; gap: 4px; }
.pipeline-derived-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.pipeline-derived-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}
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
.bottom-actions { margin-top: 20px; text-align: center; }
</style>
