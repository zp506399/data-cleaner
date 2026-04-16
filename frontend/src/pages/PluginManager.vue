<template>
  <div class="plugin-manager-page">
    <div class="page-header">
      <h2>插件管理</h2>
      <el-button type="primary" @click="showUploadDialog = true">
        <el-icon><Upload /></el-icon> 上传插件
      </el-button>
    </div>

    <el-row :gutter="16">
      <el-col :span="8" v-for="plugin in pluginStore.plugins" :key="plugin.name">
        <el-card shadow="hover" class="plugin-card">
          <template #header>
            <div class="plugin-header">
              <span class="plugin-name">{{ plugin.name }}</span>
              <el-tag size="small">v{{ plugin.version }}</el-tag>
            </div>
          </template>
          <p class="plugin-desc">{{ plugin.description }}</p>
          <el-button text type="primary" @click="viewConfig(plugin.name)">查看配置说明</el-button>
        </el-card>
      </el-col>
    </el-row>

    <el-empty v-if="!pluginStore.plugins.length && !pluginStore.loading" description="暂无插件" />

    <!-- 上传插件对话框 -->
    <el-dialog v-model="showUploadDialog" title="上传自定义插件" width="400px">
      <el-upload drag :auto-upload="false" :on-change="handlePluginFile" :limit="1" accept=".py,.zip">
        <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
        <div class="el-upload__text">拖拽 .py 或 .zip 文件或 <em>点击上传</em></div>
      </el-upload>
      <template #footer>
        <el-button @click="showUploadDialog = false">取消</el-button>
        <el-button type="primary" @click="handleUpload">上传</el-button>
      </template>
    </el-dialog>

    <!-- 配置说明对话框 -->
    <el-dialog v-model="showConfigDialog" title="插件配置说明" width="500px">
      <pre class="config-schema">{{ configSchema }}</pre>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Upload, UploadFilled } from '@element-plus/icons-vue'
import { usePluginStore } from '@/stores/plugin'
import { uploadPlugin, getPluginConfig } from '@/api/plugin'

const pluginStore = usePluginStore()
const showUploadDialog = ref(false)
const showConfigDialog = ref(false)
const configSchema = ref('')
const pluginFile = ref<File | null>(null)

function handlePluginFile(file: any) {
  pluginFile.value = file.raw
}

async function handleUpload() {
  if (!pluginFile.value) return ElMessage.warning('请选择文件')
  await uploadPlugin(pluginFile.value)
  ElMessage.success('插件上传成功')
  showUploadDialog.value = false
  pluginStore.fetchPlugins()
}

async function viewConfig(name: string) {
  try {
    const res = await getPluginConfig(name) as any
    configSchema.value = JSON.stringify(res, null, 2)
  } catch {
    configSchema.value = '暂无配置说明'
  }
  showConfigDialog.value = true
}

onMounted(() => pluginStore.fetchPlugins())
</script>

<style scoped>
.plugin-manager-page { padding: 20px; }
.page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 20px; background: #fff; padding: 16px 20px; border-radius: 8px; }
.page-header h2 { margin: 0; font-size: 20px; }
.plugin-card { margin-bottom: 16px; }
.plugin-header { display: flex; justify-content: space-between; align-items: center; }
.plugin-name { font-weight: 600; font-size: 16px; }
.plugin-desc { color: #666; font-size: 14px; margin: 0 0 12px; min-height: 40px; }
.config-schema { background: #f5f5f5; padding: 16px; border-radius: 4px; font-size: 13px; overflow-x: auto; }
</style>
