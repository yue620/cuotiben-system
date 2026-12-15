<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { errorMessage } from '../api/client'
import { listPapers, paperExportUrl } from '../api/mistakes'
import type { PaperSummary } from '../api/types'
import { formatDateTime } from '../format'

const route = useRoute()
const papers = ref<PaperSummary[]>([])
const loading = ref(true)
const error = ref('')

const createdId = computed(() => Number(route.query.created) || null)

async function load() {
  loading.value = true
  error.value = ''
  try {
    papers.value = await listPapers()
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div>
    <header class="page-head">
      <h2>试卷库</h2>
      <div class="head-actions">
        <RouterLink class="secondary head-link" data-testid="back-to-list" to="/mistakes">
          返回错题列表
        </RouterLink>
      </div>
    </header>

    <p class="sheet-note">
      试卷按生成时的题目保存快照，原错题之后被删除或修改，都不影响已生成试卷的导出。
    </p>

    <p v-if="loading" role="status" class="status" data-testid="papers-loading">
      <span class="dots" aria-hidden="true"></span>加载中…
    </p>
    <div v-else-if="error" role="alert" class="error" data-testid="papers-error">
      <p>{{ error }}</p>
      <button type="button" data-testid="papers-retry" @click="load">重试</button>
    </div>
    <div v-else-if="papers.length === 0" class="empty" data-testid="papers-empty">
      <p>还没有生成过试卷，<RouterLink to="/mistakes">去错题列表选题</RouterLink>吧</p>
    </div>

    <ul v-else class="paper-list">
      <li
        v-for="paper in papers"
        :key="paper.id"
        class="paper-card"
        :class="{ fresh: paper.id === createdId }"
        data-testid="paper-item"
      >
        <div class="paper-main">
          <h3 data-testid="paper-title">
            {{ paper.title }}
            <span v-if="paper.id === createdId" class="fresh-tag">刚刚生成</span>
          </h3>
          <p class="paper-meta">
            <span v-if="paper.class_name">{{ paper.class_name }} · </span>
            <span>考试日期 {{ paper.exam_date }}</span>
            <span> · {{ paper.question_count }} 道题</span>
          <time>生成于 {{ formatDateTime(paper.created_at) }}</time>
          </p>
        </div>
        <a
          class="secondary paper-download"
          :href="paperExportUrl(paper.id)"
          :download="`${paper.title}.docx`"
          data-testid="paper-export"
        >
          下载 Word
        </a>
      </li>
    </ul>
  </div>
</template>
