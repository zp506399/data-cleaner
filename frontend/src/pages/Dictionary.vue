<template>
  <div class="dictionary-page">
    <div class="page-header">
      <h2>数据字典</h2>
      <div>
        <el-button @click="showImportDialog = true">
          <el-icon><Upload /></el-icon> Excel 导入
        </el-button>
        <el-button type="primary" @click="showCreateDialog = true">
          <el-icon><Plus /></el-icon> 新建字典
        </el-button>
      </div>
    </div>

    <el-table :data="dictStore.dictionaries" v-loading="dictStore.loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="字典名称" min-width="200" />
      <el-table-column prop="group_name" label="分组" width="120" />
      <el-table-column prop="source" label="来源" width="100" />
      <el-table-column prop="version" label="版本" width="80" />
      <el-table-column prop="updated_at" label="更新时间" width="180" />
      <el-table-column label="操作" width="200" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="editDictionary(row)">编辑</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新建字典对话框 -->
    <el-dialog v-model="showCreateDialog" :title="editingDict ? '编辑字典' : '新建字典'" width="600px">
      <el-form :model="dictForm" label-width="100px">
        <el-form-item label="字典名称" required>
          <el-input v-model="dictForm.name" />
        </el-form-item>
        <el-form-item label="分组">
          <el-input v-model="dictForm.group_name" />
        </el-form-item>
        <el-form-item label="字段定义">
          <div v-for="(field, idx) in dictForm.fields" :key="idx" style="margin-bottom: 8px; display: flex; gap: 8px; width: 100%">
            <el-input v-model="field.field_name" placeholder="字段名" style="flex: 1" />
            <el-input v-model="field.field_code" placeholder="编码" style="flex: 1" />
            <el-select v-model="field.field_type" style="width: 100px">
              <el-option label="文本" value="string" />
              <el-option label="数值" value="number" />
              <el-option label="日期" value="date" />
              <el-option label="枚举" value="enum" />
            </el-select>
            <el-button @click="dictForm.fields.splice(idx, 1)" type="danger" :icon="Delete" circle size="small" />
          </div>
          <el-button text type="primary" @click="addDictField">添加字段</el-button>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showCreateDialog = false">取消</el-button>
        <el-button type="primary" @click="handleSave">保存</el-button>
      </template>
    </el-dialog>

    <!-- Excel 导入对话框 -->
    <el-dialog v-model="showImportDialog" title="Excel 导入字典" width="400px">
      <el-upload drag :auto-upload="false" :on-change="handleImportFile" :limit="1" accept=".xlsx,.xls">
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">拖拽文件或 <em>点击上传</em></div>
      </el-upload>
      <template #footer>
        <el-button @click="showImportDialog = false">取消</el-button>
        <el-button type="primary" @click="handleImport">导入</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, Upload, UploadFilled, Delete } from '@element-plus/icons-vue'
import { useDictionaryStore } from '@/stores/dictionary'
import { importFromExcel } from '@/api/dictionary'

const dictStore = useDictionaryStore()
const showCreateDialog = ref(false)
const showImportDialog = ref(false)
const editingDict = ref<any>(null)
const importFile = ref<File | null>(null)

const dictForm = ref({
  name: '',
  group_name: 'default',
  fields: [] as { field_name: string; field_code: string; field_type: string; description: string; values: any[] }[],
})

function addDictField() {
  dictForm.value.fields.push({ field_name: '', field_code: '', field_type: 'string', description: '', values: [] })
}

function editDictionary(row: any) {
  editingDict.value = row
  dictForm.value = {
    name: row.name,
    group_name: row.group_name,
    fields: row.fields || [],
  }
  showCreateDialog.value = true
}

async function handleSave() {
  if (!dictForm.value.name) return ElMessage.warning('请输入字典名称')
  await dictStore.addDictionary(dictForm.value)
  showCreateDialog.value = false
  editingDict.value = null
  dictForm.value = { name: '', group_name: 'default', fields: [] }
  ElMessage.success('保存成功')
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该字典？', '确认')
  await dictStore.removeDictionary(id)
  ElMessage.success('删除成功')
}

function handleImportFile(file: any) {
  importFile.value = file.raw
}

async function handleImport() {
  if (!importFile.value) return ElMessage.warning('请选择文件')
  await importFromExcel(importFile.value)
  ElMessage.success('导入成功')
  showImportDialog.value = false
  dictStore.fetchDictionaries()
}

onMounted(() => dictStore.fetchDictionaries())
</script>

<style scoped>
.dictionary-page { padding: 20px; background: #fff; border-radius: 8px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; }
.page-header h2 { margin: 0; font-size: 20px; }
</style>
