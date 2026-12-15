<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { errorMessage } from '../api/client'
import {
  batchDeleteMistakes,
  createPaper,
  getStats,
  listMistakes,
  listSubjects,
  listTags,
} from '../api/mistakes'
import type { Mistake, Stats, Subject, Tag } from '../api/types'
import FilterBar from '../components/FilterBar.vue'
import MasteryControl from '../components/MasteryControl.vue'
import { filtersFromQuery, hasActiveFilters, queryFromFilters, type FilterState } from '../filters'
import { formatDateTime, formatPercent, difficultyLabel } from '../format'
import { subjectColor } from '../subject-color'

const route = useRoute()
const router = useRouter()

const filters = ref<FilterState>(filtersFromQuery(route.query))
const subjects = ref<Subject[]>([])
const tags = ref<Tag[]>([])
/** 当前 tags 是按哪个学科取的，用来判断学科切换后是否需要重拉标签 */
const tagsSubjectId = ref<number | undefined>(filters.value.subject_id)
const items = ref<Mistake[]>([])
const total = ref(0)
const overallTotal = ref(0)
const nextPage = ref(1)
const loading = ref(true)
const error = ref('')
const notice = ref('')

const stats = ref<Stats | null>(null)
const statsError = ref('')
const batchMode = ref(false)
const selected = ref<number[]>([])
const batchBusy = ref(false)
const batchNotice = ref('')
const batchError = ref('')

const paperMode = ref(false)
const paperIds = ref<number[]>([])
const paperDialog = ref(false)
const paperTitle = ref('')
const paperClass = ref('')
const paperDate = ref('')
const paperBusy = ref(false)
const paperError = ref('')

/** 已选题目按列表当前顺序排列，组卷时题号才连续且与页面一致。 */
const selectedPaperIds = computed(() =>
  items.value.filter((mistake) => paperIds.value.includes(mistake.id)).map((mistake) => mistake.id),
)
const allPageSelected = computed(
  () => items.value.length > 0 && items.value.every((mistake) => paperIds.value.includes(mistake.id)),
)

const currentSubjectStats = computed(
  () => stats.value?.subjects.find((s) => s.subject_id === filters.value.subject_id) ?? null,
)
/** 选中的题里达到四级、真正会被清理的那些 */
const eligibleIds = computed(() =>
  items.value
    .filter((m) => selected.value.includes(m.id) && m.mastery_level >= 4)
    .map((m) => m.id),
)

async function load(reset = true) {
  if (reset) {
    items.value = []
    nextPage.value = 1
  }
  loading.value = true
  error.value = ''
  try {
    const page = await listMistakes({ page: nextPage.value, page_size: 20, ...filters.value })
    items.value = reset ? page.items : [...items.value, ...page.items]
    total.value = page.total
    overallTotal.value = page.overall_total
    nextPage.value = page.page + 1
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    loading.value = false
  }
}

/** 概况条独立加载：失败只降级这一条，不影响列表（FR-007）。 */
async function loadStats() {
  statsError.value = ''
  try {
    stats.value = await getStats()
  } catch (e) {
    stats.value = null
    statsError.value = errorMessage(e)
  }
}

async function applyFilters(next: FilterState) {
  exitBatch()
  exitPaper()
  // 注意：v-model 已经把 filters 改成 next，所以要跟"标签是按哪个学科取的"比较
  const subjectChanged = next.subject_id !== tagsSubjectId.value
  filters.value = next
  // 学科变了，标签选项要换成该学科的；换不掉的已选标签一并清掉，避免筛出空结果
  if (subjectChanged) await syncTags()
  await router.replace({ query: queryFromFilters(filters.value) })
  await load()
}

/**
 * 按当前学科重新拉取标签选项，并记住这批标签属于哪个学科。
 * 参数：无，学科取自 filters.subject_id。
 * 返回：Promise，标签就绪后 resolve。
 * 失败行为：网络错误只写进 notice，旧标签列表保留，不影响列表加载。
 */
async function syncTags() {
  const subjectId = filters.value.subject_id
  try {
    tags.value = await listTags(subjectId)
  } catch (e) {
    notice.value = errorMessage(e)
    return
  }
  tagsSubjectId.value = subjectId
  const kept = filters.value.tags.filter((name) => tags.value.some((t) => t.name === name))
  if (kept.length !== filters.value.tags.length) {
    filters.value = { ...filters.value, tags: kept }
    notice.value = '所选知识点标签不属于当前学科，已自动清除'
  }
}

function toggleBatch() {
  if (batchMode.value) {
    exitBatch()
    return
  }
  exitPaper()
  batchMode.value = true
  selected.value = []
  batchNotice.value = ''
  batchError.value = ''
}

function exitBatch() {
  batchMode.value = false
  selected.value = []
}

/** 组卷模式与批量清理互斥，避免两套勾选状态串在一起。 */
function togglePaperMode() {
  if (paperMode.value) {
    exitPaper()
    return
  }
  exitBatch()
  paperMode.value = true
  paperIds.value = []
  paperError.value = ''
}

function exitPaper() {
  paperMode.value = false
  paperIds.value = []
  paperDialog.value = false
  paperError.value = ''
}

function togglePaperPick(id: number) {
  paperIds.value = paperIds.value.includes(id)
    ? paperIds.value.filter((x) => x !== id)
    : [...paperIds.value, id]
}

function toggleAllPaper() {
  const pageIds = items.value.map((mistake) => mistake.id)
  if (allPageSelected.value) {
    // 只取消当前页，保留其他页已勾选的题
    paperIds.value = paperIds.value.filter((id) => !pageIds.includes(id))
  } else {
    paperIds.value = [...new Set([...paperIds.value, ...pageIds])]
  }
}

/** 打开表单时带上当天日期与默认标题，用户仍可改写。 */
function openPaperDialog() {
  if (selectedPaperIds.value.length === 0) return
  const today = new Date()
  const localDate = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`
  if (!paperTitle.value) paperTitle.value = `错题试卷 · ${localDate}`
  if (!paperDate.value) paperDate.value = localDate
  paperError.value = ''
  paperDialog.value = true
}

async function submitPaper() {
  if (paperBusy.value) return
  const title = paperTitle.value.trim()
  if (!title) {
    paperError.value = '请填写试卷标题'
    return
  }
  if (selectedPaperIds.value.length === 0) {
    paperError.value = '请至少选择一道错题'
    return
  }

  paperBusy.value = true
  paperError.value = ''
  try {
    const paper = await createPaper({
      title,
      class_name: paperClass.value.trim(),
      exam_date: paperDate.value || null,
      mistake_ids: selectedPaperIds.value,
    })
    exitPaper()
    await router.push({ name: 'papers', query: { created: String(paper.id) } })
  } catch (e) {
    paperError.value = errorMessage(e)
  } finally {
    paperBusy.value = false
  }
}

function togglePick(id: number) {
  selected.value = selected.value.includes(id)
    ? selected.value.filter((x) => x !== id)
    : [...selected.value, id]
}

async function runBatchDelete() {
  if (batchBusy.value || eligibleIds.value.length === 0) return
  const ids = [...selected.value]
  const count = eligibleIds.value.length
  if (!window.confirm(`确定清理选中的 ${count} 道已掌握错题吗？此操作不可撤销。`)) return

  batchBusy.value = true
  batchError.value = ''
  batchNotice.value = ''
  try {
    const result = await batchDeleteMistakes(ids)
    const deleted = new Set(result.deleted_ids)
    items.value = items.value.filter((m) => !deleted.has(m.id))
    total.value = Math.max(0, total.value - result.deleted_ids.length)
    overallTotal.value = Math.max(0, overallTotal.value - result.deleted_ids.length)
    const kept = result.skipped
    const parts = [`已清理 ${result.deleted_ids.length} 道`]
    if (kept.length > 0) {
      const detail = kept.map((k) => `#${k.id} 当前 ${k.mastery_level} 级`).join('、')
      parts.push(`${kept.length} 道未达到四级，已保留（${detail}）`)
    }
    batchNotice.value = parts.join('；')
    exitBatch()
    await loadStats()
  } catch (e) {
    // 失败时列表与勾选都保持原样
    batchError.value = errorMessage(e)
  } finally {
    batchBusy.value = false
  }
}

/** 学科、标签列表加载完成后，剔除已经失效的筛选条件（FR-010）。 */
async function loadMeta() {
  try {
    subjects.value = await listSubjects()
  } catch (e) {
    notice.value = errorMessage(e)
    return
  }
  const next: FilterState = { ...filters.value, tags: [...filters.value.tags] }
  const removed: string[] = []
  if (next.subject_id != null && !subjects.value.some((s) => s.id === next.subject_id)) {
    delete next.subject_id
    removed.push('学科')
  }
  // 标签按学科取：没选学科就是全库标签
  try {
    tags.value = await listTags(next.subject_id)
  } catch (e) {
    notice.value = errorMessage(e)
    return
  }
  tagsSubjectId.value = next.subject_id
  const keptTags = next.tags.filter((name) => tags.value.some((t) => t.name === name))
  if (keptTags.length !== next.tags.length) {
    next.tags = keptTags
    removed.push('标签')
  }
  if (removed.length > 0) {
    notice.value = `部分筛选条件已失效（${removed.join('、')}），已自动清除`
    await applyFilters(next)
  }
}

function onMasteryUpdated(updated: Mistake) {
  const f = filters.value
  const outOfRange =
    (f.mastery_min != null && updated.mastery_level < f.mastery_min) ||
    (f.mastery_max != null && updated.mastery_level > f.mastery_max)
  if (outOfRange) {
    // 调级后不再符合筛选条件：立即消失，总数减一
    items.value = items.value.filter((m) => m.id !== updated.id)
    total.value = Math.max(0, total.value - 1)
  } else {
    const index = items.value.findIndex((m) => m.id === updated.id)
    if (index >= 0) items.value[index] = updated
  }
  void loadStats()
}

function goCleanup() {
  void applyFilters({ ...filters.value, mastery_min: 4, mastery_max: undefined })
}

onMounted(() => {
  void loadMeta()
  void load()
  void loadStats()
})
</script>

<template>
  <div>
    <header class="page-head">
      <h2>我的错题</h2>
      <div class="head-actions">
        <p v-if="total > 0 || hasActiveFilters(filters)" class="count" data-testid="count">
          共 {{ total }} 道错题
        </p>
        <button
          v-if="items.length > 0 && !batchMode && !paperMode"
          type="button"
          class="secondary batch-toggle"
          data-testid="paper-toggle"
          @click="togglePaperMode"
        >
          组卷
        </button>
        <button
          v-if="items.length > 0 && !batchMode && !paperMode"
          type="button"
          class="secondary batch-toggle"
          data-testid="batch-toggle"
          @click="toggleBatch"
        >
          批量清理
        </button>
        <RouterLink class="secondary head-link" data-testid="papers-link" to="/papers">
          试卷库
        </RouterLink>
      </div>
    </header>

    <section class="overview" data-testid="overview">
      <template v-if="stats">
        <span>
          全库 <strong data-testid="overview-total">{{ stats.total }}</strong> 道 · 已掌握
          <strong data-testid="overview-mastered">{{ stats.mastered_count }}</strong> 道 · 掌握率
          <strong data-testid="overview-rate">{{ formatPercent(stats.mastered_count, stats.total) }}</strong>
        </span>
        <span v-if="currentSubjectStats" class="overview-subject" data-testid="overview-subject">
          当前学科：{{ currentSubjectStats.total }} 道 · 已掌握 {{ currentSubjectStats.mastered_count }} 道
        </span>
      </template>
      <span v-else-if="statsError" role="alert" class="overview-error" data-testid="overview-error">
        统计加载失败
        <button type="button" data-testid="overview-retry" @click="loadStats">重试</button>
      </span>
      <span v-else class="overview-subject">统计加载中…</span>
      <RouterLink class="overview-link" to="/stats">查看统计 →</RouterLink>
    </section>

    <button
      v-if="overallTotal > 100"
      type="button"
      class="capacity"
      data-testid="capacity"
      @click="goCleanup"
    >
      已超过 100 题，建议清理已熟练的题
    </button>

    <FilterBar
      v-model="filters"
      :subjects="subjects"
      :tags="tags"
      :result-total="total"
      @update:model-value="applyFilters"
    />

    <p v-if="notice" class="notice" data-testid="notice">{{ notice }}</p>
    <p v-if="batchNotice" class="notice" data-testid="batch-notice">{{ batchNotice }}</p>
    <p v-if="batchError" role="alert" class="error" data-testid="batch-error">{{ batchError }}</p>

    <p v-if="loading && items.length === 0" role="status" class="status" data-testid="loading">
      <span class="dots" aria-hidden="true"></span>加载中…
    </p>
    <div v-else-if="error" role="alert" class="error" data-testid="error">
      <p>{{ error }}</p>
      <!-- 列表为空时才需要单独的重试；已有内容时，"加载更多"按钮就是重试入口 -->
      <button v-if="items.length === 0" type="button" data-testid="retry" @click="load()">
        重试
      </button>
    </div>
    <div v-else-if="items.length === 0 && hasActiveFilters(filters)" class="empty" data-testid="no-results">
      <p>没有符合条件的错题</p>
      <button type="button" class="secondary" data-testid="clear-filters" @click="applyFilters({ tags: [] })">
        清除全部条件
      </button>
    </div>
    <div v-else-if="items.length === 0" class="empty" data-testid="empty">
      <svg viewBox="0 0 120 120" class="empty-art" aria-hidden="true">
        <rect x="26" y="14" width="68" height="92" rx="6" fill="#fffdf6" stroke="#1f2a44" stroke-width="3" />
        <path d="M26 34h68M26 54h68M26 74h68M26 94h68" stroke="#c9dbe9" stroke-width="2" />
        <path d="M44 14v92" stroke="#e8a09a" stroke-width="2" />
        <circle cx="26" cy="30" r="3.5" fill="#1f2a44" />
        <circle cx="26" cy="60" r="3.5" fill="#1f2a44" />
        <circle cx="26" cy="90" r="3.5" fill="#1f2a44" />
        <path d="M58 44q8-8 16 0t16 0" stroke="#d0312d" stroke-width="3" fill="none" stroke-linecap="round" />
      </svg>
      <p>本子还是空的，<RouterLink to="/">去录入第一道</RouterLink>吧</p>
    </div>

    <ul class="list">
      <li
        v-for="(m, index) in items"
        :key="m.id"
        class="card"
        :class="{
          picking: batchMode || paperMode,
          picked: batchMode ? selected.includes(m.id) : paperIds.includes(m.id),
        }"
        :style="{ '--accent': subjectColor(m.subject.id), '--i': index % 12 }"
        data-testid="item"
      >
        <label v-if="batchMode" class="pick">
          <input
            type="checkbox"
            data-testid="pick"
            :checked="selected.includes(m.id)"
            :aria-label="`选择：${m.content}`"
            @change="togglePick(m.id)"
          />
        </label>
        <label v-else-if="paperMode" class="pick">
          <input
            type="checkbox"
            data-testid="paper-pick"
            :checked="paperIds.includes(m.id)"
            :aria-label="`加入试卷：${m.content}`"
            @change="togglePaperPick(m.id)"
          />
        </label>
        <RouterLink
          v-if="!batchMode && !paperMode"
          class="title"
          :to="{ name: 'detail', params: { id: m.id } }"
        >
          {{ m.content }}
        </RouterLink>
        <span v-else class="title">{{ m.content }}</span>
        <p class="meta">
          <span class="chip subject">{{ m.subject.name }}</span>
          <span class="chip difficulty">难度 {{ difficultyLabel(m.difficulty) }}</span>
          <span v-for="tag in m.tags" :key="tag" class="chip tag"># {{ tag }}</span>
        </p>
        <p class="foot">
          <time>{{ formatDateTime(m.created_at) }}</time>
          <MasteryControl :mistake="m" @update="onMasteryUpdated" />
        </p>
      </li>
    </ul>

    <button
      v-if="items.length < total"
      type="button"
      class="secondary more"
      data-testid="more"
      @click="load(false)"
    >
      加载更多
    </button>

    <div v-if="paperMode" class="batch-bar paper-bar" data-testid="paper-bar">
      <label class="select-all">
        <input
          type="checkbox"
          data-testid="paper-select-all"
          :checked="allPageSelected"
          @change="toggleAllPaper"
        />
        全选本页
      </label>
      <p data-testid="paper-summary">已选 {{ selectedPaperIds.length }} 道</p>
      <p v-if="selectedPaperIds.length > 100" class="hint" data-testid="paper-limit-hint">
        一次最多组 100 道题
      </p>
      <button
        type="button"
        data-testid="paper-create"
        :disabled="selectedPaperIds.length === 0 || selectedPaperIds.length > 100"
        @click="openPaperDialog"
      >
        生成试卷
      </button>
      <button type="button" class="secondary" data-testid="paper-cancel" @click="exitPaper">
        取消
      </button>
    </div>

    <div
      v-if="paperDialog"
      class="modal-backdrop"
      data-testid="paper-dialog"
      @click.self="paperDialog = false"
    >
      <section class="paper-dialog" role="dialog" aria-modal="true" aria-labelledby="paper-dialog-title">
        <h3 id="paper-dialog-title">填写试卷信息</h3>
        <p class="dialog-summary">已选 {{ selectedPaperIds.length }} 道题，将按列表顺序编号</p>
        <form @submit.prevent="submitPaper">
          <label class="field">
            <span>试卷标题</span>
            <input
              v-model="paperTitle"
              type="text"
              maxlength="100"
              required
              data-testid="paper-title"
            />
          </label>
          <label class="field">
            <span>班级（选填）</span>
            <input
              v-model="paperClass"
              type="text"
              maxlength="50"
              data-testid="paper-class"
            />
          </label>
          <label class="field">
            <span>日期</span>
            <input v-model="paperDate" type="date" data-testid="paper-date" />
          </label>
          <p v-if="paperError" role="alert" class="error" data-testid="paper-error">
            {{ paperError }}
          </p>
          <div class="dialog-actions">
            <button type="submit" data-testid="paper-submit" :disabled="paperBusy">
              {{ paperBusy ? '生成中…' : '生成并保存' }}
            </button>
            <button
              type="button"
              class="secondary"
              data-testid="paper-dialog-cancel"
              @click="paperDialog = false"
            >
              取消
            </button>
          </div>
        </form>
      </section>
    </div>

    <div v-if="batchMode" class="batch-bar" data-testid="batch-bar">
      <p data-testid="batch-summary">
        已选 {{ selected.length }} 道 · 可清理 {{ eligibleIds.length }} 道
      </p>
      <p v-if="selected.length > 0 && eligibleIds.length === 0" class="hint" data-testid="batch-hint">
        选中的题都未达到四级，暂不能清理
      </p>
      <button
        type="button"
        class="danger"
        data-testid="batch-delete"
        :disabled="eligibleIds.length === 0 || batchBusy"
        @click="runBatchDelete"
      >
        {{ batchBusy ? '清理中…' : '清理所选' }}
      </button>
      <button type="button" class="secondary" data-testid="batch-cancel" @click="exitBatch">
        取消
      </button>
    </div>
  </div>
</template>
