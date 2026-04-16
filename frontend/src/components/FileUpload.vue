<template>
  <el-upload
    drag
    :auto-upload="false"
    :on-change="handleChange"
    :limit="limit"
    :accept="accept"
    :file-list="fileList"
  >
    <el-icon class="el-icon--upload"><UploadFilled /></el-icon>
    <div class="el-upload__text">拖拽文件到此处，或 <em>点击上传</em></div>
    <template #tip>
      <div class="el-upload__tip">{{ tip }}</div>
    </template>
  </el-upload>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { UploadFilled } from '@element-plus/icons-vue'

withDefaults(defineProps<{
  accept?: string
  limit?: number
  tip?: string
}>(), {
  accept: '.xlsx,.xls,.csv',
  limit: 1,
  tip: '支持 .xlsx / .xls / .csv 格式',
})

const fileList = ref<any[]>([])
const emit = defineEmits<{
  (e: 'select', file: File): void
}>()

function handleChange(file: any) {
  emit('select', file.raw)
}
</script>
