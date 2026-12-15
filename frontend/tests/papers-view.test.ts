import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import { routes } from '../src/router'
import PapersView from '../src/views/PapersView.vue'
import { installFakeBackend } from './helpers/fake-backend'

const PAPERS = [
  {
    id: 8,
    title: '错题试卷 · 2026-12-09',
    class_name: '软件2班',
    exam_date: '2026-12-09',
    created_at: '2026-12-09T10:00:00Z',
    question_count: 5,
  },
  {
    id: 3,
    title: '期末复习卷',
    class_name: '',
    exam_date: '2026-11-20',
    created_at: '2026-11-20T09:00:00Z',
    question_count: 12,
  },
]

async function mountPapers(path = '/papers') {
  const router = createRouter({ history: createMemoryHistory(), routes })
  router.push(path)
  await router.isReady()
  const wrapper = mount(PapersView, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

afterEach(() => vi.unstubAllGlobals())

describe('PapersView', () => {
  it('lists history with class, date, question count and a docx download link', async () => {
    installFakeBackend({ 'GET /api/papers': () => ({ data: { items: PAPERS } }) })

    const wrapper = await mountPapers()

    const items = wrapper.findAll('[data-testid="paper-item"]')
    expect(items).toHaveLength(2)
    expect(items[0].find('[data-testid="paper-title"]').text()).toContain('错题试卷 · 2026-12-09')
    expect(items[0].text()).toContain('软件2班')
    expect(items[0].text()).toContain('2026-12-09')
    expect(items[0].text()).toContain('5 道题')
    expect(items[0].find('[data-testid="paper-export"]').attributes('href')).toBe('/api/papers/8/export')
    expect(items[0].find('[data-testid="paper-export"]').attributes('download')).toBe('错题试卷 · 2026-12-09.docx')
    // 空班级不渲染多余的分隔符
    expect(items[1].text()).not.toContain(' · 考试日期')
  })

  it('marks the paper just created on the list page', async () => {
    installFakeBackend({ 'GET /api/papers': () => ({ data: { items: PAPERS } }) })

    const wrapper = await mountPapers('/papers?created=8')

    expect(wrapper.findAll('[data-testid="paper-item"]')[0].classes()).toContain('fresh')
    expect(wrapper.findAll('[data-testid="paper-item"]')[0].text()).toContain('刚刚生成')
  })

  it('shows an empty state pointing back to the mistake list', async () => {
    installFakeBackend({ 'GET /api/papers': () => ({ data: { items: [] } }) })

    const wrapper = await mountPapers()

    const empty = wrapper.find('[data-testid="papers-empty"]')
    expect(empty.text()).toContain('还没有生成过试卷')
    expect(empty.find('a').attributes('href')).toBe('/mistakes')
  })

  it('shows the server error and retries', async () => {
    let attempts = 0
    installFakeBackend({
      'GET /api/papers': () => {
        attempts += 1
        return attempts === 1 ? { status: 500, message: '服务器开小差了' } : { data: { items: PAPERS } }
      },
    })

    const wrapper = await mountPapers()
    expect(wrapper.find('[data-testid="papers-error"]').text()).toContain('服务器开小差了')

    await wrapper.find('[data-testid="papers-retry"]').trigger('click')
    await flushPromises()

    expect(wrapper.find('[data-testid="papers-error"]').exists()).toBe(false)
    expect(wrapper.findAll('[data-testid="paper-item"]')).toHaveLength(2)
  })
})
