import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '../src/router'
import StatsView from '../src/views/StatsView.vue'
import { installFakeBackend } from './helpers/fake-backend'

const STATS = {
  total: 12,
  mastered_count: 7,
  unmastered_count: 5,
  levels: [
    { level: 1, count: 3 },
    { level: 2, count: 2 },
    { level: 3, count: 0 },
    { level: 4, count: 5 },
    { level: 5, count: 2 },
  ],
  subjects: [
    {
      subject_id: 2,
      name: '数学',
      total: 6,
      mastered_count: 4,
      levels: [
        { level: 1, count: 1 },
        { level: 2, count: 1 },
        { level: 3, count: 0 },
        { level: 4, count: 3 },
        { level: 5, count: 1 },
      ],
    },
    {
      subject_id: 3,
      name: '英语',
      total: 6,
      mastered_count: 3,
      levels: [
        { level: 1, count: 2 },
        { level: 2, count: 1 },
        { level: 3, count: 0 },
        { level: 4, count: 2 },
        { level: 5, count: 1 },
      ],
    },
  ],
}

const TREND = {
  period: 'week',
  start: '2026-09-14',
  end: '2026-10-05',
  points: [
    { date: '2026-09-14', label: '9/14', total: 2, new_count: 2 },
    { date: '2026-09-21', label: '9/21', total: 5, new_count: 3 },
    { date: '2026-09-28', label: '9/28', total: 9, new_count: 4 },
    { date: '2026-10-05', label: '10/5', total: 12, new_count: 3 },
  ],
}

/** 统计页会并发请求掌握统计与趋势，测试统一挂上两个接口。 */
function installStatsBackend(stats = STATS) {
  return installFakeBackend({
    'GET /api/stats': () => ({ data: stats }),
    'GET /api/stats/trend': (request) => {
      const period = new URL(request.url, 'http://localhost').searchParams.get('period') ?? 'week'
      return { data: { ...TREND, period } }
    },
  })
}

async function mountStats() {
  const router = createRouter({ history: createMemoryHistory(), routes })
  router.push('/stats')
  await router.isReady()
  const wrapper = mount(StatsView, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

afterEach(() => vi.unstubAllGlobals())

describe('StatsView', () => {
  it('shows the full-library overview: total, mastered, unmastered and mastery rate', async () => {
    installStatsBackend()

    const wrapper = await mountStats()

    expect(wrapper.find('[data-testid="stats-total"]').text()).toBe('12')
    expect(wrapper.find('[data-testid="stats-mastered"]').text()).toBe('7')
    expect(wrapper.find('[data-testid="stats-unmastered"]').text()).toBe('5')
    expect(wrapper.find('[data-testid="stats-rate"]').text()).toBe('58%')
  })

  it('lists all five mastery levels with their counts and proportional bars', async () => {
    installStatsBackend()

    const wrapper = await mountStats()

    const rows = wrapper.findAll('[data-testid="level-row"]')
    expect(rows).toHaveLength(5)
    expect(rows.map((row) => row.attributes('data-level'))).toEqual(['1', '2', '3', '4', '5'])
    expect(rows[0].text()).toContain('3')
    expect(rows[2].text()).toContain('0')
    // 一级 3/12 = 25%，条宽按占比
    const bar = rows[0].find('[data-testid="level-bar"]')
    expect((bar.element as HTMLElement).style.width).toBe('25%')
  })

  it('breaks the statistics down by subject and drills into one on click', async () => {
    installStatsBackend()

    const wrapper = await mountStats()

    const rows = wrapper.findAll('[data-testid="subject-row"]')
    expect(rows).toHaveLength(2)
    expect(rows[0].text()).toContain('数学')
    expect(rows[0].text()).toContain('6')
    expect(rows[0].text()).toContain('67%')

    expect(wrapper.find('[data-testid="subject-detail"]').exists()).toBe(false)

    await rows[0].trigger('click')

    const detail = wrapper.find('[data-testid="subject-detail"]')
    expect(detail.exists()).toBe(true)
    expect(detail.text()).toContain('数学')
    expect(detail.text()).toContain('四级')
    // 下钻不改变全库口径
    expect(wrapper.find('[data-testid="stats-total"]').text()).toBe('12')

    await rows[0].trigger('click')
    expect(wrapper.find('[data-testid="subject-detail"]').exists()).toBe(false)
  })

  it('shows the subject name and mastery rate without expanding the row', async () => {
    installStatsBackend()

    const wrapper = await mountStats()

    const row = wrapper.findAll('[data-testid="subject-row"]')[0]
    expect(row.find('.row-name').text()).toBe('数学')
    expect(row.find('.row-rate').text()).toBe('67%')
    // 学科名与掌握率直接在行内，展开只用于看五级明细
    expect(wrapper.find('[data-testid="subject-detail"]').exists()).toBe(false)
  })

  it('shows a friendly empty state instead of zeroes and percentages', async () => {
    installFakeBackend({
      'GET /api/stats': () => ({
        data: { total: 0, mastered_count: 0, unmastered_count: 0, levels: STATS.levels.map((l) => ({ ...l, count: 0 })), subjects: [] },
      }),
      'GET /api/stats/trend': () => ({ data: { ...TREND, points: TREND.points.map((p) => ({ ...p, total: 0, new_count: 0 })) } }),
    })

    const wrapper = await mountStats()

    const empty = wrapper.find('[data-testid="empty"]')
    expect(empty.text()).toContain('还没有错题')
    expect(empty.find('a').attributes('href')).toBe('/')
    expect(wrapper.find('[data-testid="stats-total"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="level-row"]').exists()).toBe(false)
  })

  it('shows the error and retries', async () => {
    let attempts = 0
    installFakeBackend({
      'GET /api/stats': () => {
        attempts += 1
        return attempts === 1 ? { status: 500, message: '服务器开小差了，请稍后再试' } : { data: STATS }
      },
      'GET /api/stats/trend': () => ({ data: TREND }),
    })

    const wrapper = await mountStats()
    expect(wrapper.find('[data-testid="error"]').text()).toContain('服务器开小差了，请稍后再试')

    await wrapper.find('[data-testid="retry"]').trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="error"]').exists()).toBe(false)
    expect(wrapper.find('[data-testid="stats-total"]').text()).toBe('12')
  })

  it('draws two svg trend lines with axes, legend and latest values', async () => {
    installStatsBackend()

    const wrapper = await mountStats()
    const charts = wrapper.findAll('[data-testid="trend-chart"]')

    expect(charts).toHaveLength(2)
    expect(charts[0].attributes('data-series')).toBe('total')
    expect(charts[1].attributes('data-series')).toBe('new_count')
    expect(charts[0].text()).toContain('错题总量')
    expect(charts[0].text()).toContain('最新 12 道')
    expect(charts[1].text()).toContain('新增错题')
    expect(charts[1].text()).toContain('最新 3 道')
    // 手写 SVG：有轴线、刻度和折线路径
    expect(charts[0].findAll('path')).toHaveLength(1)
    expect(charts[0].findAll('text').length).toBeGreaterThan(4)
  })

  it('shows the bucket label and value on hover', async () => {
    installStatsBackend()

    const wrapper = await mountStats()
    const chart = wrapper.findAll('[data-testid="trend-chart"]')[0]
    expect(chart.find('.trend-tooltip').exists()).toBe(false)

    await chart.findAll('rect')[1].trigger('mouseenter')

    expect(chart.find('.trend-tooltip').text()).toContain('9/21 · 5 道')
  })

  it('switches day, week and month and refetches the matching period', async () => {
    const { calls } = installStatsBackend()

    const wrapper = await mountStats()
    expect(calls.filter((c) => c.url.startsWith('/api/stats/trend')).at(-1)?.url).toContain('period=week')

    await wrapper.find('[data-testid="period-day"]').trigger('click')
    await flushPromises()
    expect(calls.filter((c) => c.url.startsWith('/api/stats/trend')).at(-1)?.url).toContain('period=day')

    await wrapper.find('[data-testid="period-month"]').trigger('click')
    await flushPromises()
    expect(calls.filter((c) => c.url.startsWith('/api/stats/trend')).at(-1)?.url).toContain('period=month')
  })

  it('keeps the overview usable when only the trend request fails', async () => {
    installFakeBackend({
      'GET /api/stats': () => ({ data: STATS }),
      'GET /api/stats/trend': () => ({ status: 500, message: '趋势服务暂时不可用' }),
    })

    const wrapper = await mountStats()

    expect(wrapper.find('[data-testid="stats-total"]').text()).toBe('12')
    expect(wrapper.find('[data-testid="trend-error"]').text()).toContain('趋势服务暂时不可用')
  })
})
