<script setup lang="ts">
import { computed, ref } from 'vue'
import type { TrendPoint } from '../api/types'

const props = defineProps<{
  title: string
  points: TrendPoint[]
  valueKey: 'total' | 'new_count'
  color: string
}>()

const width = 720
const height = 250
const margin = { left: 46, right: 18, top: 24, bottom: 32 }
const plotWidth = width - margin.left - margin.right
const plotHeight = height - margin.top - margin.bottom
const hoverIndex = ref<number | null>(null)

/** 取一个能被 4 等分、且不小于数据的整数上限，让纵轴刻度都是整数。 */
function niceMax(value: number): number {
  return Math.max(4, Math.ceil(value / 4) * 4)
}

const values = computed(() => props.points.map((point) => point[props.valueKey]))
const yMax = computed(() => niceMax(Math.max(0, ...values.value)))
const latest = computed(() => (values.value.length ? values.value[values.value.length - 1] : 0))

const coords = computed(() =>
  props.points.map((point, index) => ({
    ...point,
    value: point[props.valueKey],
    x:
      props.points.length === 1
        ? margin.left + plotWidth / 2
        : margin.left + (index / (props.points.length - 1)) * plotWidth,
    y: margin.top + plotHeight - (point[props.valueKey] / yMax.value) * plotHeight,
  })),
)

const linePath = computed(() =>
  coords.value.map((point, index) => `${index === 0 ? 'M' : 'L'} ${point.x} ${point.y}`).join(' '),
)

const yTicks = computed(() =>
  [0, 1, 2, 3, 4].map((step) => {
    const value = (yMax.value / 4) * step
    return { value, y: margin.top + plotHeight - (value / yMax.value) * plotHeight }
  }),
)

/** 横轴最多标 5 个刻度；首尾标签向内对齐，避免被 SVG 边缘裁掉。 */
const xTicks = computed(() => {
  const count = props.points.length
  const anchor = (index: number) =>
    index === 0 ? 'start' : index === count - 1 ? 'end' : 'middle'
  if (count <= 5) {
    return coords.value.map((point, index) => ({ ...point, anchor: anchor(index) }))
  }
  const indexes = new Set([
    0,
    Math.round((count - 1) / 4),
    Math.round((count - 1) / 2),
    Math.round(((count - 1) * 3) / 4),
    count - 1,
  ])
  return [...indexes]
    .sort((a, b) => a - b)
    .map((index) => ({ ...coords.value[index], anchor: anchor(index) }))
})

const hoverPoint = computed(() =>
  hoverIndex.value == null ? null : coords.value[hoverIndex.value] ?? null,
)

const tooltipX = computed(() => {
  if (!hoverPoint.value) return 0
  return Math.min(Math.max(hoverPoint.value.x - 56, margin.left), width - margin.right - 112)
})

const tooltipY = computed(() => {
  if (!hoverPoint.value) return 0
  return Math.max(margin.top, hoverPoint.value.y - 44)
})

const hitWidth = computed(() => Math.max(12, plotWidth / Math.max(1, props.points.length - 1)))
</script>

<template>
  <figure class="trend-chart" data-testid="trend-chart" :data-series="valueKey">
    <figcaption class="trend-legend">
      <span class="trend-dot" :style="{ background: color }" aria-hidden="true"></span>
      <span>{{ title }}</span>
      <small>最新 {{ latest }} 道</small>
    </figcaption>

    <svg :viewBox="`0 0 ${width} ${height}`" role="img" :aria-label="`${title}折线图`">
      <g aria-hidden="true">
        <line
          v-for="tick in yTicks"
          :key="`grid-${tick.value}`"
          :x1="margin.left"
          :x2="width - margin.right"
          :y1="tick.y"
          :y2="tick.y"
          class="trend-gridlines"
        />
        <text
          v-for="tick in yTicks"
          :key="`y-${tick.value}`"
          :x="margin.left - 8"
          :y="tick.y + 4"
          text-anchor="end"
          class="trend-axis"
        >
          {{ tick.value }}
        </text>
        <text
          v-for="tick in xTicks"
          :key="`x-${tick.date}`"
          :x="tick.x"
          :y="height - 10"
          :text-anchor="tick.anchor"
          class="trend-axis"
        >
          {{ tick.label }}
        </text>
        <line
          :x1="margin.left"
          :x2="width - margin.right"
          :y1="margin.top + plotHeight"
          :y2="margin.top + plotHeight"
          class="trend-axis-line"
        />
        <path :d="linePath" fill="none" :stroke="color" stroke-width="2.4" vector-effect="non-scaling-stroke" />
        <circle
          v-for="point in coords"
          :key="`dot-${point.date}`"
          :cx="point.x"
          :cy="point.y"
          r="3.2"
          :fill="color"
        />
        <line
          v-if="hoverPoint"
          :x1="hoverPoint.x"
          :x2="hoverPoint.x"
          :y1="margin.top"
          :y2="margin.top + plotHeight"
          class="trend-crosshair"
        />
        <rect
          v-for="(point, index) in coords"
          :key="`hit-${point.date}`"
          :x="point.x - hitWidth / 2"
          :y="margin.top"
          :width="hitWidth"
          :height="plotHeight"
          fill="transparent"
          @mouseenter="hoverIndex = index"
          @mouseleave="hoverIndex = null"
          @click="hoverIndex = index"
        />
      </g>
      <g v-if="hoverPoint" aria-hidden="true" class="trend-tooltip">
        <rect :x="tooltipX" :y="tooltipY" width="112" height="34" rx="6" />
        <text :x="tooltipX + 56" :y="tooltipY + 22" text-anchor="middle">
          {{ hoverPoint.label }} · {{ hoverPoint.value }} 道
        </text>
      </g>
    </svg>
  </figure>
</template>
