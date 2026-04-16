<template>
  <el-table
    :data="data"
    v-loading="loading"
    stripe
    border
    :max-height="maxHeight"
    style="width: 100%"
  >
    <el-table-column
      v-for="col in columns"
      :key="col"
      :prop="col"
      :label="col"
      :min-width="colWidth"
      show-overflow-tooltip
    />
  </el-table>
</template>

<script setup lang="ts">
withDefaults(defineProps<{
  columns: string[]
  data: Record<string, any>[]
  loading?: boolean
  maxHeight?: number | string
  colWidth?: number
}>(), {
  loading: false,
  maxHeight: 500,
  colWidth: 150,
})
</script>
