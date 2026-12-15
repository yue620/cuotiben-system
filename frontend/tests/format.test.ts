import { describe, expect, it } from 'vitest'
import { formatDateTime, formatPercent } from '../src/format'

describe('formatDateTime', () => {
  it.each([
    ['Asia/Shanghai', '2026-10-03 16:30'],
    ['UTC', '2026-10-03 08:30'],
    ['America/Los_Angeles', '2026-10-03 01:30'],
  ])('renders a UTC timestamp in %s as %s', (timeZone, expected) => {
    expect(formatDateTime('2026-10-03T08:30:00Z', timeZone)).toBe(expected)
  })

  it('accepts fractional seconds as returned by the server', () => {
    expect(formatDateTime('2026-10-03T08:30:00.030246Z', 'UTC')).toBe('2026-10-03 08:30')
  })
})

describe('formatPercent', () => {
  it.each([
    [7, 12, '58%'],
    [2, 3, '67%'],
    [0, 5, '0%'],
    [5, 5, '100%'],
  ])('renders %s/%s as %s, rounded to a whole percent', (part, total, expected) => {
    expect(formatPercent(part, total)).toBe(expected)
  })

  it('shows a dash instead of dividing by zero', () => {
    expect(formatPercent(0, 0)).toBe('—')
  })
})
