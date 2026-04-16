<template>
  <el-container class="main-layout">
    <el-aside :width="isCollapse ? '64px' : '220px'" class="aside">
      <div class="logo">
        <img src="/vite.svg" alt="logo" class="logo-icon" />
        <span v-show="!isCollapse" class="logo-text">DataScrub</span>
      </div>
      <el-menu
        :default-active="activeMenu"
        :collapse="isCollapse"
        router
        background-color="#001529"
        text-color="#ffffffa6"
        active-text-color="#ffffff"
        class="side-menu"
      >
        <el-menu-item index="/tasks">
          <el-icon><List /></el-icon>
          <template #title>任务列表</template>
        </el-menu-item>

        <el-menu-item index="/dictionaries">
          <el-icon><Collection /></el-icon>
          <template #title>数据字典</template>
        </el-menu-item>

        <el-menu-item index="/plugins">
          <el-icon><SetUp /></el-icon>
          <template #title>插件管理</template>
        </el-menu-item>

        <el-menu-item index="/templates">
          <el-icon><Document /></el-icon>
          <template #title>模板管理</template>
        </el-menu-item>
      </el-menu>
    </el-aside>

    <el-container>
      <el-header class="header">
        <el-icon class="collapse-btn" @click="isCollapse = !isCollapse">
          <Fold v-if="!isCollapse" />
          <Expand v-else />
        </el-icon>
        <div class="header-right">
          <span class="app-title">数据清洗平台</span>
        </div>
      </el-header>
      <el-main class="main-content">
        <router-view />
      </el-main>
    </el-container>
  </el-container>
</template>

<script setup lang="ts">
import { ref, computed } from 'vue'
import { useRoute } from 'vue-router'
import { List, Collection, SetUp, Document, Fold, Expand } from '@element-plus/icons-vue'

const route = useRoute()
const isCollapse = ref(false)

const activeMenu = computed(() => {
  const path = route.path
  if (path.startsWith('/task/')) return '/tasks'
  return path
})
</script>

<style scoped>
.main-layout {
  height: 100vh;
}
.aside {
  background-color: #001529;
  transition: width 0.3s;
  overflow: hidden;
}
.logo {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 0 16px;
  border-bottom: 1px solid #ffffff1a;
}
.logo-icon {
  width: 32px;
  height: 32px;
}
.logo-text {
  color: #fff;
  font-size: 18px;
  font-weight: 600;
  margin-left: 10px;
  white-space: nowrap;
}
.side-menu {
  border-right: none;
}
.header {
  display: flex;
  align-items: center;
  background: #fff;
  border-bottom: 1px solid #f0f0f0;
  padding: 0 20px;
  height: 60px;
}
.collapse-btn {
  font-size: 20px;
  cursor: pointer;
  color: #333;
}
.header-right {
  margin-left: auto;
}
.app-title {
  font-size: 16px;
  color: #333;
  font-weight: 500;
}
.main-content {
  background: #f5f5f5;
  min-height: calc(100vh - 60px);
}
</style>
