<template>
  <div class="task-list-page">
    <div class="page-header">
      <h2>清洗任务</h2>
      <el-button type="primary" @click="showCreateDialog = true">
        <el-icon><Plus /></el-icon> 新建任务
      </el-button>
    </div>

    <el-table :data="taskStore.tasks" v-loading="taskStore.loading" stripe>
      <el-table-column prop="id" label="ID" width="80" />
      <el-table-column prop="name" label="任务名称" min-width="200" />
      <el-table-column prop="source_type" label="数据源类型" width="120">
        <template #default="{ row }">
          <el-tag :type="sourceTagType(row.source_type)">{{ sourceLabel(row.source_type) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="status" label="状态" width="120">
        <template #default="{ row }">
          <el-tag :type="statusTagType(row.status)">{{ statusLabel(row.status) }}</el-tag>
        </template>
      </el-table-column>
      <el-table-column prop="created_at" label="创建时间" width="180" />
      <el-table-column label="操作" width="280" fixed="right">
        <template #default="{ row }">
          <el-button size="small" @click="goToTask(row.id)">进入任务</el-button>
          <el-button size="small" type="danger" @click="handleDelete(row.id)">删除</el-button>
        </template>
      </el-table-column>
    </el-table>

    <!-- 新建任务对话框 -->
    <el-dialog v-model="showCreateDialog" title="新建清洗任务" width="500px">
      <el-form :model="newTask" label-width="100px">
        <el-form-item label="任务名称" required>
          <el-input v-model="newTask.name" placeholder="请输入任务名称" />
        </el-form-item>
        <el-form-item label="数据源类型" required>
          <el-select v-model="newTask.source_type" placeholder="请选择数据源类型">
            <el-option label="Excel 文件" value="excel" />
            <el-option label="CSV 文件" value="csv" />
            <el-option label="数据库直连" value="database" />
          </el-select>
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
import { useRouter } from 'vue-router'
import { ElMessageBox, ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useTaskStore } from '@/stores/task'
import type { SourceType, TaskStatus } from '@/types'

const router = useRouter()
const taskStore = useTaskStore()
const showCreateDialog = ref(false)
const newTask = ref({ name: '', source_type: 'excel' as SourceType })

const sourceLabel = (type: string) => ({ excel: 'Excel', csv: 'CSV', database: '数据库' }[type] || type)
const sourceTagType = (_type: string) => ('' as const) // default
const statusLabel = (s: TaskStatus) => ({ draft: '草稿', running: '运行中', completed: '已完成', failed: '失败' }[s] || s)
const statusTagType = (s: TaskStatus) => ({ draft: 'info', running: 'warning', completed: 'success', failed: 'danger' }[s] as any)

async function handleCreate() {
  if (!newTask.value.name) return ElMessage.warning('请输入任务名称')
  const task = await taskStore.addTask(newTask.value)
  showCreateDialog.value = false
  newTask.value = { name: '', source_type: 'excel' }
  ElMessage.success('任务创建成功')
  router.push(`/task/${task.id}/datasource`)
}

async function handleDelete(id: number) {
  await ElMessageBox.confirm('确定删除该任务？', '确认')
  await taskStore.removeTask(id)
  ElMessage.success('删除成功')
}

function goToTask(id: number) {
  router.push(`/task/${id}/datasource`)
}

onMounted(() => taskStore.fetchTasks())
</script>

<style scoped>
.task-list-page {
  padding: 20px;
  background: #fff;
  border-radius: 8px;
}
.page-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.page-header h2 {
  margin: 0;
  font-size: 20px;
}
</style>
