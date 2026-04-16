<template>
  <div class="dictionary-page">
    <div class="page-header">
      <h2>数据字典</h2>
      <div class="header-actions">
        <el-button @click="handleDownloadTemplate" :loading="downloadingTemplate">
          下载模板
        </el-button>
        <el-button @click="showImportDialog = true">
          <el-icon><Upload /></el-icon>
          Excel 导入
        </el-button>
        <el-button type="primary" @click="openCreateDialog">
          <el-icon><Plus /></el-icon>
          新建字典
        </el-button>
      </div>
    </div>

    <el-table :data="dictStore.dictionaries" v-loading="dictStore.loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="字典名称" min-width="220" />
      <el-table-column prop="group_name" label="分组" width="160" />
      <el-table-column prop="source" label="来源" width="120" />
      <el-table-column label="映射数" width="100">
        <template #default="{ row }">
          {{ row.values?.length ?? 0 }}
        </template>
      </el-table-column>
      <el-table-column prop="version" label="版本" width="90" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="editDictionary(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <el-dialog v-model="showCreateDialog" :title="editingDict ? '编辑字典' : '新建字典'" width="860px">
      <el-form :model="dictForm" label-width="100px">
        <el-form-item label="字典名称" required>
          <el-input v-model="dictForm.name" placeholder="例如：性别代码表" />
        </el-form-item>
        <el-form-item label="分组">
          <el-input v-model="dictForm.group_name" placeholder="例如：基础信息" />
        </el-form-item>
        <el-form-item label="值映射" required>
          <div class="value-editor">
            <el-alert
              type="info"
              :closable="false"
              show-icon
              title="单个字典只维护一套“显示值 -> 编码值”映射，适合直接给清洗插件复用。"
            />

            <div class="value-toolbar">
              <span>映射列表</span>
              <el-button text type="primary" @click="addValueRow">添加映射</el-button>
            </div>

            <el-empty
              v-if="!dictForm.values?.length"
              description="暂无映射，请手工添加或通过 Excel 导入。"
            />

            <div v-else class="values-list">
              <div v-for="(value, idx) in dictForm.values" :key="idx" class="value-row">
                <el-input v-model="value.label" placeholder="显示值，例如：男" />
                <el-input v-model="value.code" placeholder="编码值，例如：1" />
                <el-button @click="removeValueRow(idx)" type="danger" :icon="Delete" circle />
              </div>
            </div>
          </div>
        </el-form-item>
      </el-form>

      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="showImportDialog" title="Excel 导入字典" width="520px">
      <el-alert
        type="info"
        :closable="false"
        show-icon
        title="导入模板需要包含两列：显示值、编码值。文件名会作为新字典名称。"
        style="margin-bottom: 16px"
      />
      <div class="import-example">
        <div>示例：</div>
        <div>男 | 1</div>
        <div>女 | 2</div>
        <div>未知 | 9</div>
      </div>
      <el-upload drag :auto-upload="false" :on-change="handleImportFile" :limit="1" accept=".xlsx,.xlsm">
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">拖拽文件到这里，或 <em>点击上传</em></div>
        <template #tip>
          <div class="el-upload__tip">仅支持 `.xlsx` / `.xlsm`，重复显示值或编码值会自动去重。</div>
        </template>
      </el-upload>

      <template #footer>
        <el-button @click="showImportDialog = false">取消</el-button>
        <el-button type="primary" @click="handleImport">导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Delete, Plus, Upload, UploadFilled } from '@element-plus/icons-vue'
import {
  downloadDictionaryTemplate,
  importFromExcel,
  type DictionaryCreate,
  type DictionaryResponse,
  type DictionaryValue,
} from '@/api/dictionary'
import { useDictionaryStore } from '@/stores/dictionary'

const dictStore = useDictionaryStore()
const showCreateDialog = ref(false)
const showImportDialog = ref(false)
const editingDict = ref<DictionaryResponse | null>(null)
const importFile = ref<File | null>(null)
const downloadingTemplate = ref(false)

const dictForm = ref<DictionaryCreate>({
  name: '',
  group_name: 'default',
  values: [],
})

function createEmptyValue(): DictionaryValue {
  return { label: '', code: '' }
}

function downloadBlob(blob: Blob, filename: string) {
  const url = URL.createObjectURL(blob)
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = filename
  anchor.click()
  URL.revokeObjectURL(url)
}

function resetForm() {
  dictForm.value = {
    name: '',
    group_name: 'default',
    values: [],
  }
  editingDict.value = null
}

function addValueRow() {
  dictForm.value.values = [...(dictForm.value.values ?? []), createEmptyValue()]
}

function removeValueRow(index: number) {
  dictForm.value.values = (dictForm.value.values ?? []).filter((_, idx) => idx !== index)
}

function normalizeValues(values: DictionaryValue[] = []) {
  return values.map((value) => ({
    label: value?.label ?? '',
    code: value?.code ?? '',
  }))
}

function openCreateDialog() {
  resetForm()
  addValueRow()
  showCreateDialog.value = true
}

function editDictionary(row: DictionaryResponse) {
  editingDict.value = row
  dictForm.value = {
    name: row.name,
    group_name: row.group_name,
    source: row.source,
    source_config: row.source_config,
    version: row.version,
    values: normalizeValues(row.values),
  }
  showCreateDialog.value = true
}

async function handleDownloadTemplate() {
  downloadingTemplate.value = true
  try {
    const blob = await downloadDictionaryTemplate()
    downloadBlob(blob, 'datascrub_dictionary_template.xlsx')
    ElMessage.success('模板下载成功')
  } finally {
    downloadingTemplate.value = false
  }
}

async function handleSave() {
  if (!dictForm.value.name?.trim()) {
    ElMessage.warning('请输入字典名称')
    return
  }

  const normalizedValues = normalizeValues(dictForm.value.values ?? [])
    .map((value) => ({
      label: value.label.trim(),
      code: value.code.trim(),
    }))
    .filter((value) => value.label || value.code)

  if (!normalizedValues.length) {
    ElMessage.warning('请至少维护一条显示值/编码值映射')
    return
  }

  const labelSet = new Set<string>()
  const codeSet = new Set<string>()
  for (const item of normalizedValues) {
    if (!item.label || !item.code) {
      ElMessage.warning('显示值和编码值都不能为空')
      return
    }
    if (labelSet.has(item.label)) {
      ElMessage.warning(`显示值重复：${item.label}`)
      return
    }
    if (codeSet.has(item.code)) {
      ElMessage.warning(`编码值重复：${item.code}`)
      return
    }
    labelSet.add(item.label)
    codeSet.add(item.code)
  }

  const payload: DictionaryCreate = {
    name: dictForm.value.name.trim(),
    group_name: dictForm.value.group_name?.trim() || 'default',
    source: editingDict.value?.source ?? 'manual',
    source_config: editingDict.value?.source_config ?? null,
    version: editingDict.value?.version ?? '1.0.0',
    values: normalizedValues,
  }

  if (editingDict.value) {
    await dictStore.updateExistingDictionary(editingDict.value.id, payload)
  } else {
    await dictStore.addDictionary(payload)
  }

  showCreateDialog.value = false
  resetForm()
  ElMessage.success('保存成功')
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该字典吗？', '确认')
  await dictStore.removeDictionary(id)
  ElMessage.success('删除成功')
}

function handleImportFile(file: { raw?: File }) {
  importFile.value = file.raw ?? null
}

async function handleImport() {
  if (!importFile.value) {
    ElMessage.warning('请选择文件')
    return
  }

  const dictionary = await importFromExcel(importFile.value) as DictionaryResponse
  ElMessage.success(`导入成功：${dictionary?.name ?? '新字典'}`)
  showImportDialog.value = false
  importFile.value = null
  await dictStore.fetchDictionaries()
}

onMounted(() => {
  dictStore.fetchDictionaries()
})
</script>

<style scoped>
.dictionary-page { padding: 20px; background: #fff; border-radius: 8px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; font-size: 20px; }
.header-actions { display: flex; gap: 8px; }
.value-editor { display: flex; flex-direction: column; gap: 12px; width: 100%; }
.value-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.values-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.value-row {
  display: grid;
  grid-template-columns: 1fr 1fr 40px;
  gap: 8px;
}
.import-example {
  margin-bottom: 16px;
  color: #606266;
  font-size: 13px;
  line-height: 1.7;
}
</style>
