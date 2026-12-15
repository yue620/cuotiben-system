import type { Difficulty } from './api/types'

/** 难度中文名：接口只传 easy/medium/hard，界面统一显示易/中/难。 */
export const DIFFICULTY_LABELS: Record<Difficulty, string> = {
  easy: '易',
  medium: '中',
  hard: '难',
}

/** 把难度枚举转成中文；未知值回退为“中”，避免旧数据出现空白。 */
export function difficultyLabel(value: Difficulty | null | undefined): string {
  return value ? (DIFFICULTY_LABELS[value] ?? '中') : '中'
}

/** 掌握率：四舍五入为整数百分比；总数为 0 时显示"—"，避免 0/0。 */
export function formatPercent(part: number, total: number): string {
  if (total <= 0) return '—'
  return `${Math.round((part / total) * 100)}%`
}

/** 把服务端的 UTC 时间显示成 "2026-10-03 16:30"；不传时区就用浏览器所在时区。
 *
 * @param iso 服务端返回的 ISO 时间字符串，必须带时区
 * @param timeZone 可选 IANA 时区；省略时使用浏览器时区
 * @returns 年-月-日 时:分 的本地时间文本
 */
export function formatDateTime(iso: string, timeZone?: string): string {
  // sv-SE 的日期格式恰好是 "年-月-日 时:分"
  return new Intl.DateTimeFormat('sv-SE', {
    timeZone,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    hourCycle: 'h23',
  }).format(new Date(iso))
}
