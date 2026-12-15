<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { errorMessage } from '../api/client'
import { getStats, getTrend } from '../api/mistakes'
import type { Stats, SubjectStats, Trend, TrendPeriod } from '../api/types'
import { formatPercent } from '../format'
import { subjectColor } from '../subject-color'
import TrendChart from '../components/TrendChart.vue'

const LEVEL_LABELS: Record<number, string> = {
  1: '一级 · 完全不会',
  2: '二级 · 不太熟',
  3: '三级 · 半熟',
  4: '四级 · 熟练掌握',
  5: '五级 · 完全掌握',
}

const PERIODS: { value: TrendPeriod; label: string }[] = [
  { value: 'day', label: '日' },
  { value: 'week', label: '周' },
  { value: 'month', label: '月' },
]

const stats = ref<Stats | null>(null)
const loading = ref(true)
const error = ref('')
const expandedId = ref<number | null>(null)

const period = ref<TrendPeriod>('week')
const trend = ref<Trend | null>(null)
const trendLoading = ref(true)
const trendError = ref('')

async function load() {
  loading.value = true
  error.value = ''
  try {
    stats.value = await getStats()
  } catch (e) {
    stats.value = null
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

/** 条形宽度按占全库的比例；总数为 0 时宽度为 0。 */
function barWidth(count: number, total: number): string {
  return total > 0 ? `${(count / total) * 100}%` : '0%'
}

/** 趋势失败只降级趋势区，不影响上方掌握统计。 */
async function loadTrend() {
  trendLoading.value = true
  trendError.value = ''
  try {
    trend.value = await getTrend({ period: period.value })
  } catch (e) {
    trend.value = null
    trendError.value = errorMessage(e)
  } finally {
    trendLoading.value = false
  }
}

/** 切换日/周/月后重新取数；同一周期重复点击不重复请求。 */
function setPeriod(next: TrendPeriod) {
  if (period.value === next) return
  period.value = next
  void loadTrend()
}

function toggle(subject: SubjectStats) {
  expandedId.value = expandedId.value === subject.subject_id ? null : subject.subject_id
}

onMounted(() => {
  void load()
  void loadTrend()
})
</script>

<template>
  <div>
  <header class="page-head">
    <h2>统计</h2>
    <p v-if="stats && stats.total > 0" class="count" data-testid="scope">全库掌握情况</p>
  </header>

  <p v-if="loading" role="status" class="status" data-testid="loading">
    <span class="dots" aria-hidden="true"></span>加载中…
  </p>
  <div v-else-if="error" role="alert" class="error" data-testid="error">
    <p>{{ error }}</p>
    <button type="button" data-testid="retry" @click="load">重试</button>
  </div>
  <div v-else-if="stats && stats.total === 0" class="empty" data-testid="empty">
    <svg viewBox="0 0 120 120" class="empty-art" aria-hidden="true">
      <rect x="26" y="14" width="68" height="92" rx="6" fill="#fffdf6" stroke="#1f2a44" stroke-width="3" />
      <path d="M26 34h68M26 54h68M26 74h68M26 94h68" stroke="#c9dbe9" stroke-width="2" />
      <path d="M44 14v92" stroke="#e8a09a" stroke-width="2" />
    </svg>
    <p>还没有错题，<RouterLink to="/">去录入第一道</RouterLink>吧</p>
    <p class="hint">录入后这里会显示掌握程度分布与各学科的题量</p>
  </div>

  <template v-else-if="stats">
    <section class="stat-grid" data-testid="overview">
      <div class="stat-card">
        <span class="stat-label">总题数</span>
        <strong class="stat-value" data-testid="stats-total">{{ stats.total }}</strong>
      </div>
      <div class="stat-card">
        <span class="stat-label">已掌握（≥四级）</span>
        <strong class="stat-value green" data-testid="stats-mastered">{{ stats.mastered_count }}</strong>
      </div>
      <div class="stat-card">
        <span class="stat-label">待攻克</span>
        <strong class="stat-value red" data-testid="stats-unmastered">{{ stats.unmastered_count }}</strong>
      </div>
      <div class="stat-card">
        <span class="stat-label">掌握率</span>
        <strong class="stat-value" data-testid="stats-rate">
          {{ formatPercent(stats.mastered_count, stats.total) }}
        </strong>
      </div>
    </section>

    <section class="sheet stats-block" data-testid="trends">
      <div class="trend-head">
        <h3>错题趋势</h3>
        <div class="period-switch" role="group" aria-label="统计周期">
          <button
            v-for="item in PERIODS"
            :key="item.value"
            type="button"
            class="period-button"
            :class="{ on: period === item.value }"
            :aria-pressed="period === item.value"
            :data-testid="`period-${item.value}`"
            @click="setPeriod(item.value)"
          >
            {{ item.label }}
          </button>
        </div>
      </div>

      <p v-if="trendLoading" role="status" class="status" data-testid="trend-loading">
        <span class="dots" aria-hidden="true"></span>趋势加载中…
      </p>
      <p v-else-if="trendError" role="alert" class="error" data-testid="trend-error">
        趋势加载失败：{{ trendError }}
        <button type="button" data-testid="trend-retry" @click="loadTrend">重试</button>
      </p>
      <div v-else-if="trend" class="trend-grid" data-testid="trend-charts">
        <TrendChart
          title="错题总量"
          :points="trend.points"
          value-key="total"
          color="var(--blue)"
        />
        <TrendChart
          title="新增错题"
          :points="trend.points"
          value-key="new_count"
          color="var(--red)"
        />
      </div>
    </section>

    <section class="sheet stats-block">
      <h3>掌握程度分布</h3>
      <ul class="level-list">
        <li
          v-for="item in stats.levels"
          :key="item.level"
          class="level-row"
          data-testid="level-row"
          :data-level="item.level"
        >
          <span class="level-name">{{ LEVEL_LABELS[item.level] }}</span>
          <span class="level-track">
            <span class="level-bar" data-testid="level-bar" :style="{ width: barWidth(item.count, stats.total) }"></span>
          </span>
          <span class="level-count">{{ item.count }} 道</span>
        </li>
      </ul>
    </section>

    <section class="sheet stats-block" data-testid="subjects">
      <h3>学科分布</h3>
      <p v-if="stats.subjects.length === 0" class="empty">还没有按学科归类的错题</p>
      <ul v-else class="subject-list">
        <li v-for="subject in stats.subjects" :key="subject.subject_id" class="subject-item">
          <button
            type="button"
            class="subject-row"
            data-testid="subject-row"
            :style="{ '--accent': subjectColor(subject.subject_id) }"
            :aria-expanded="expandedId === subject.subject_id"
            @click="toggle(subject)"
          >
            <span class="row-dot" aria-hidden="true"></span>
            <span class="row-name">{{ subject.name }}</span>
            <span class="row-count">{{ subject.total }} 道</span>
            <span class="row-mastered">已掌握 {{ subject.mastered_count }}</span>
            <span class="row-rate">{{ formatPercent(subject.mastered_count, subject.total) }}</span>
            <span class="row-chevron" aria-hidden="true">
              {{ expandedId === subject.subject_id ? '▾' : '▸' }}
            </span>
          </button>
          <div v-if="expandedId === subject.subject_id" class="subject-detail" data-testid="subject-detail">
            <p class="detail-title">
              {{ subject.name }}：共 {{ subject.total }} 道，已掌握 {{ subject.mastered_count }} 道
            </p>
            <ul class="level-list compact">
              <li v-for="item in subject.levels" :key="item.level" class="level-row">
                <span class="level-name">{{ LEVEL_LABELS[item.level] }}</span>
                <span class="level-track">
                  <span
                    class="level-bar"
                    :style="{ width: barWidth(item.count, subject.total) }"
                  ></span>
                </span>
                <span class="level-count">{{ item.count }} 道</span>
              </li>
            </ul>
            <RouterLink
              class="go-review"
              :to="{ name: 'list', query: { subject_id: String(subject.subject_id) } }"
            >
              去复习这门课 →
            </RouterLink>
          </div>
        </li>
      </ul>
    </section>
  </template>
  </div>
</template>
