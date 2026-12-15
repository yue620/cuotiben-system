<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Subject, Tag } from '../api/types'
import { hasActiveFilters, type FilterState } from '../filters'

const props = defineProps<{
  subjects: Subject[]
  tags: Tag[]
  modelValue: FilterState
  /** 当前全部筛选条件命中的题数；为空时不显示，避免加载前给出错误数字 */
  resultTotal?: number
}>()

const emit = defineEmits<{ (e: 'update:modelValue', value: FilterState): void }>()

const LEVELS = ['一级', '二级', '三级', '四级', '五级']

const expanded = ref(true)
const keyword = ref(props.modelValue.q ?? '')

watch(
  () => props.modelValue.q,
  (q) => {
    keyword.value = q ?? ''
  },
)

const anyActive = computed(() => hasActiveFilters(props.modelValue))

function change(patch: Partial<FilterState>) {
  emit('update:modelValue', { ...props.modelValue, ...patch })
}

function onSubject(event: Event) {
  const value = (event.target as HTMLSelectElement).value
  change(value === '' ? { subject_id: undefined } : { subject_id: Number(value) })
}

function toggleTag(name: string) {
  const tags = props.modelValue.tags.includes(name)
    ? props.modelValue.tags.filter((t) => t !== name)
    : [...props.modelValue.tags, name]
  change({ tags })
}

function onMastery(bound: 'mastery_min' | 'mastery_max', event: Event) {
  const value = (event.target as HTMLSelectElement).value
  change(value === '' ? { [bound]: undefined } : { [bound]: Number(value) })
}

/** 难度下拉：空值表示不限，其余只接受三个固定枚举。 */
function onDifficulty(event: Event) {
  const value = (event.target as HTMLSelectElement).value
  change(
    value === ''
      ? { difficulty: undefined }
      : { difficulty: value as 'easy' | 'medium' | 'hard' },
  )
}

function submitKeyword() {
  const q = keyword.value.trim()
  change({ q: q === '' ? undefined : q })
}

function clearAll() {
  keyword.value = ''
  emit('update:modelValue', { tags: [] })
}

/** 标签区为空时的提示：选了学科就说明是该学科还没有标签，避免误解成全局没有。 */
const emptyTagHint = computed(() =>
  props.modelValue.subject_id != null ? '当前学科还没有知识点标签' : '还没有知识点标签',
)
</script>

<template>
  <section class="filter-bar">
    <button
      type="button"
      class="filter-toggle"
      :aria-expanded="expanded"
      data-testid="filter-toggle"
      @click="expanded = !expanded"
    >
      筛选条件
      <span aria-hidden="true">{{ expanded ? '▲' : '▼' }}</span>
    </button>

    <div v-show="expanded" class="filter-panel" data-testid="filter-panel">
      <label class="filter-field">
        学科
        <select data-testid="filter-subject" :value="modelValue.subject_id ?? ''" @change="onSubject">
          <option value="">全部学科</option>
          <option v-for="s in subjects" :key="s.id" :value="s.id">{{ s.name }}</option>
        </select>
      </label>

      <div class="filter-field">
        知识点标签 <small>多选，取交集</small>
        <div class="filter-tags">
          <button
            v-for="tag in tags"
            :key="tag.id"
            type="button"
            class="tag-chip"
            :class="{ on: modelValue.tags.includes(tag.name) }"
            :aria-pressed="modelValue.tags.includes(tag.name)"
            data-testid="filter-tag"
            @click="toggleTag(tag.name)"
          >
            # {{ tag.name }}
          </button>
          <p v-if="tags.length === 0" class="filter-hint">{{ emptyTagHint }}</p>
        </div>
      </div>

      <label class="filter-field">
        难度
        <select
          data-testid="filter-difficulty"
          :value="modelValue.difficulty ?? ''"
          @change="onDifficulty"
        >
          <option value="">全部难度</option>
          <option value="easy">易</option>
          <option value="medium">中</option>
          <option value="hard">难</option>
        </select>
      </label>

      <div class="filter-field filter-range">
        掌握程度
        <div class="range-row">
          <select
            data-testid="mastery-min"
            :value="modelValue.mastery_min ?? ''"
            aria-label="最低掌握程度"
            @change="onMastery('mastery_min', $event)"
          >
            <option value="">不限</option>
            <option v-for="(label, i) in LEVELS" :key="label" :value="i + 1">{{ label }}</option>
          </select>
          <span aria-hidden="true">～</span>
          <select
            data-testid="mastery-max"
            :value="modelValue.mastery_max ?? ''"
            aria-label="最高掌握程度"
            @change="onMastery('mastery_max', $event)"
          >
            <option value="">不限</option>
            <option v-for="(label, i) in LEVELS" :key="label" :value="i + 1">{{ label }}</option>
          </select>
        </div>
      </div>

      <form class="filter-field filter-search" @submit.prevent="submitKeyword">
        <input
          v-model="keyword"
          type="text"
          maxlength="100"
          placeholder="搜内容、答案或错因"
          data-testid="filter-q"
        />
        <button type="submit" data-testid="filter-search">搜索</button>
      </form>

      <div class="filter-foot">
        <p v-if="resultTotal != null" class="filter-count" data-testid="filter-count">
          共 {{ resultTotal }} 道符合当前条件
        </p>
        <button
          v-if="anyActive"
          type="button"
          class="filter-clear"
          data-testid="filter-clear"
          @click="clearAll"
        >
          清除全部
        </button>
      </div>
    </div>
  </section>
</template>
