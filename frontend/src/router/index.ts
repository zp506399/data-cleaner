import { createRouter, createWebHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'

const routes: RouteRecordRaw[] = [
  {
    path: '/',
    component: () => import('@/layouts/MainLayout.vue'),
    redirect: '/tasks',
    children: [
      {
        path: 'tasks',
        name: 'TaskList',
        component: () => import('@/pages/TaskList.vue'),
        meta: { title: '任务列表' },
      },
      {
        path: 'task/:id',
        name: 'TaskDetail',
        redirect: (to) => ({ name: 'DataSource', params: { id: to.params.id } }),
        children: [
          {
            path: 'datasource',
            name: 'DataSource',
            component: () => import('@/pages/DataSource.vue'),
            meta: { title: '数据源接入' },
          },
          {
            path: 'preview',
            name: 'DataPreview',
            component: () => import('@/pages/DataPreview.vue'),
            meta: { title: '数据预览' },
          },
          {
            path: 'config',
            name: 'CleanConfig',
            component: () => import('@/pages/CleanConfig.vue'),
            meta: { title: '清洗配置' },
          },
          {
            path: 'result',
            name: 'CleanResult',
            component: () => import('@/pages/CleanResult.vue'),
            meta: { title: '清洗结果' },
          },
          {
            path: 'export',
            name: 'Export',
            component: () => import('@/pages/Export.vue'),
            meta: { title: '导出' },
          },
        ],
      },
      {
        path: 'dictionaries',
        name: 'Dictionary',
        component: () => import('@/pages/Dictionary.vue'),
        meta: { title: '数据字典' },
      },
      {
        path: 'plugins',
        name: 'PluginManager',
        component: () => import('@/pages/PluginManager.vue'),
        meta: { title: '插件管理' },
      },
      {
        path: 'templates',
        name: 'TemplateManager',
        component: () => import('@/pages/TemplateManager.vue'),
        meta: { title: '模板管理' },
      },
    ],
  },
]

const router = createRouter({
  history: createWebHistory(),
  routes,
})

router.beforeEach((to, _from, next) => {
  const title = to.meta.title as string
  if (title) {
    document.title = `${title} - DataScrub`
  }
  next()
})

export default router
