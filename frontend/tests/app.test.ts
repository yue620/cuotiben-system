import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createMemoryHistory, createRouter } from 'vue-router'
import App from '../src/App.vue'
import { routes } from '../src/router'
import { installFakeBackend } from './helpers/fake-backend'

async function mountAppAt(path: string) {
  const router = createRouter({ history: createMemoryHistory(), routes })
  router.push(path)
  await router.isReady()
  const wrapper = mount(App, { global: { plugins: [router] } })
  await flushPromises()
  return wrapper
}

afterEach(() => vi.unstubAllGlobals())

describe('App', () => {
  it('offers navigation to the upload, mistake list and manage pages', async () => {
    installFakeBackend({
      'GET /api/mistakes': () => ({ data: { items: [], total: 0, page: 1, page_size: 20, overall_total: 0 } }),
      'GET /api/subjects': () => ({ data: { items: [] } }),
      'GET /api/tags': () => ({ data: { items: [] } }),
    })
    const wrapper = await mountAppAt('/mistakes')

    const hrefs = wrapper.findAll('nav a').map((a) => a.attributes('href'))

    expect(hrefs).toEqual(['/', '/mistakes', '/stats', '/manage'])
    expect(wrapper.find('nav a[aria-current="page"]').text()).toBe('错题本')
  })

  it('keeps the mistake list tab highlighted on a mistake detail page', async () => {
    installFakeBackend({
      'GET /api/mistakes/7': () => ({
        data: {
          id: 7,
          content: '题',
          answer: null,
          error_reason: null,
          subject: { id: 1, name: '语文' },
          tags: [],
          image_id: null,
          image_url: null,
          mastery_level: 1,
          difficulty: 'medium',
          mastered_at: null,
          created_at: '2026-10-03T08:30:00Z',
          updated_at: '2026-10-03T08:30:00Z',
        },
      }),
    })
    const wrapper = await mountAppAt('/mistakes/7')

    expect(wrapper.findAll('nav a[aria-current="page"]').map((a) => a.text())).toEqual(['错题本'])
  })

  it('highlights only the upload tab on the upload page', async () => {
    installFakeBackend({ 'GET /api/subjects': () => ({ data: { items: [] } }) })
    const wrapper = await mountAppAt('/')

    expect(wrapper.findAll('nav a[aria-current="page"]').map((a) => a.text())).toEqual(['录入'])
  })

  it('highlights only the manage tab on the manage page', async () => {
    installFakeBackend({
      'GET /api/subjects': () => ({ data: { items: [] } }),
      'GET /api/tags': () => ({ data: { items: [] } }),
    })
    const wrapper = await mountAppAt('/manage')

    expect(wrapper.findAll('nav a[aria-current="page"]').map((a) => a.text())).toEqual(['管理'])
  })

  it('renders every destination page when switching between tabs', async () => {
    installFakeBackend({
      'GET /api/subjects': () => ({ data: { items: [{ id: 2, name: '数学' }] } }),
      'GET /api/tags': () => ({ data: { items: [] } }),
      'GET /api/stats': () => ({
        data: {
          total: 0,
          mastered_count: 0,
          unmastered_count: 0,
          levels: [1, 2, 3, 4, 5].map((level) => ({ level, count: 0 })),
          subjects: [],
        },
      }),
      'GET /api/stats/trend': () => ({
        data: {
          period: 'week',
          start: '2026-09-14',
          end: '2026-10-05',
          points: [{ date: '2026-10-05', label: '10/5', total: 0, new_count: 0 }],
        },
      }),
      'GET /api/mistakes': () => ({
        data: { items: [], total: 0, page: 1, page_size: 20, overall_total: 0 },
      }),
    })
    const router = createRouter({ history: createMemoryHistory(), routes })
    router.push('/')
    await router.isReady()
    const wrapper = mount(App, { global: { plugins: [router] } })
    await flushPromises()

    await router.push('/stats')
    await flushPromises()
    expect(wrapper.find('[data-testid="empty"]').exists()).toBe(true)

    await router.push('/manage')
    await flushPromises()
    expect(wrapper.find('[data-testid="subjects"]').exists()).toBe(true)

    await router.push('/mistakes')
    await flushPromises()
    expect(wrapper.find('[data-testid="empty"]').exists()).toBe(true)

    await router.push('/')
    await flushPromises()
    expect(wrapper.find('[data-testid="steps"]').exists()).toBe(true)
  })
})
