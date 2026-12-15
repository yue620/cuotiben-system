import { request } from './client'
import type {
  BatchDeleteResult,
  Difficulty,
  Mistake,
  MistakeInput,
  Page,
  PaperInput,
  PaperSummary,
  Stats,
  Subject,
  Tag,
  Trend,
  TrendPeriod,
  UploadResult,
} from './types'

/** 上传题目图片并取得 OCR 草稿；网络失败或非 JSON 响应统一由 request 抛 ApiError。 */
export function uploadImage(file: File): Promise<UploadResult> {
  const body = new FormData()
  body.append('file', file)
  // 不手动设置 Content-Type：浏览器会自动带上 multipart 的 boundary
  return request<UploadResult>('/api/uploads', { method: 'POST', body })
}

/** 录入一道错题；成功后返回完整错题，失败时抛出后端的中文提示。 */
export function createMistake(input: MistakeInput): Promise<Mistake> {
  return request<Mistake>('/api/mistakes', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

export interface MistakeQuery {
  page?: number
  page_size?: number
  subject_id?: number
  tags?: string[]
  mastery_min?: number
  mastery_max?: number
  difficulty?: Difficulty
  q?: string
}

/** 分页查询错题：各筛选条件取交集，标签按重复参数传。 */
export function listMistakes(query: MistakeQuery = {}): Promise<Page<Mistake>> {
  const params = new URLSearchParams()
  params.set('page', String(query.page ?? 1))
  params.set('page_size', String(query.page_size ?? 20))
  if (query.subject_id != null) params.set('subject_id', String(query.subject_id))
  for (const tag of query.tags ?? []) params.append('tag', tag)
  if (query.mastery_min != null) params.set('mastery_min', String(query.mastery_min))
  if (query.mastery_max != null) params.set('mastery_max', String(query.mastery_max))
  if (query.difficulty) params.set('difficulty', query.difficulty)
  if (query.q) params.set('q', query.q)
  return request<Page<Mistake>>(`/api/mistakes?${params.toString()}`)
}

/** 按编号取单道错题；不存在时 request 抛 404 提示。 */
export function getMistake(id: number): Promise<Mistake> {
  return request<Mistake>(`/api/mistakes/${id}`)
}

/** 设置掌握程度 1~5；跨过四级时服务端记录掌握时间。 */
export function setMastery(id: number, level: number): Promise<Mistake> {
  return request<Mistake>(`/api/mistakes/${id}/mastery`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ level }),
  })
}

/** 编辑错题内容；掌握程度由单独接口维护。 */
export function updateMistake(id: number, input: MistakeInput): Promise<Mistake> {
  return request<Mistake>(`/api/mistakes/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

/** 删除单道错题；低于四级时后端返回 409，前端直接展示提示。 */
export function deleteMistake(id: number): Promise<null> {
  return request<null>(`/api/mistakes/${id}`, { method: 'DELETE' })
}

/** 读取全库掌握统计；统计口径不受列表筛选影响。 */
export function getStats(): Promise<Stats> {
  return request<Stats>('/api/stats')
}

/** 读取错题趋势；period 为日/周/月，可按学科与起止日期缩小范围。 */
export function getTrend(params: {
  period: TrendPeriod
  subject_id?: number
  start?: string
  end?: string
}): Promise<Trend> {
  const search = new URLSearchParams({ period: params.period })
  if (params.subject_id != null) search.set('subject_id', String(params.subject_id))
  if (params.start) search.set('start', params.start)
  if (params.end) search.set('end', params.end)
  return request<Trend>(`/api/stats/trend?${search.toString()}`)
}

/** 批量清理：服务端只删四级及以上，其余保留并在 skipped 里说明原因。 */
export function batchDeleteMistakes(ids: number[]): Promise<BatchDeleteResult> {
  return request<BatchDeleteResult>('/api/mistakes/batch-delete', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ ids }),
  })
}

/** 按选中题目创建一份试卷快照；题目不存在或超过 100 道时由后端返回中文提示。 */
export function createPaper(input: PaperInput): Promise<PaperSummary> {
  return request<PaperSummary>('/api/papers', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
}

/** 列出历史试卷，新生成的在前；只含元信息与题目数。 */
export async function listPapers(): Promise<PaperSummary[]> {
  const { items } = await request<{ items: PaperSummary[] }>('/api/papers')
  return items
}

/** 导出 Word 的直链；交给浏览器下载，因此不经过 JSON 信封解析。 */
export function paperExportUrl(id: number): string {
  return `/api/papers/${id}/export`
}

/** 读取学科列表（去掉信封里的 items）；失败抛 ApiError。 */
export async function listSubjects(): Promise<Subject[]> {
  const { items } = await request<{ items: Subject[] }>('/api/subjects')
  return items
}

/** 新建学科并返回实体；重名时后端返回 409 中文提示。 */
export function createSubject(name: string): Promise<Subject> {
  return request<Subject>('/api/subjects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

/** 修改学科名称；不存在返回 404，重名返回 409。 */
export function updateSubject(id: number, name: string): Promise<Subject> {
  return request<Subject>(`/api/subjects/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

/** 删除学科；学科下仍有错题时后端返回 409 并给出数量。 */
export function deleteSubject(id: number): Promise<null> {
  return request<null>(`/api/subjects/${id}`, { method: 'DELETE' })
}

/** 读取知识点标签及其使用次数；传 subjectId 时只取该学科用到的标签，失败抛 ApiError。 */
export async function listTags(subjectId?: number): Promise<Tag[]> {
  const query = subjectId != null ? `?subject_id=${subjectId}` : ''
  const { items } = await request<{ items: Tag[] }>(`/api/tags${query}`)
  return items
}

/** 修改标签名称；不存在返回 404，重名返回 409。 */
export function updateTag(id: number, name: string): Promise<Tag> {
  return request<Tag>(`/api/tags/${id}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name }),
  })
}

/** 删除标签；后端会先解除它与错题的关联，不存在返回 404。 */
export function deleteTag(id: number): Promise<null> {
  return request<null>(`/api/tags/${id}`, { method: 'DELETE' })
}
