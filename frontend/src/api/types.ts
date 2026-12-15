export interface Subject {
  id: number
  name: string
  mistake_count?: number
}

export interface Tag {
  id: number
  name: string
  mistake_count: number
}

export interface OcrDraft {
  status: 'ok' | 'empty' | 'failed'
  text: string
  message: string | null
}

export interface UploadResult {
  image_id: string
  image_url: string
  ocr: OcrDraft
}

export type Difficulty = 'easy' | 'medium' | 'hard'

export interface Mistake {
  id: number
  content: string
  answer: string | null
  error_reason: string | null
  subject: Subject
  tags: string[]
  image_id: string | null
  image_url: string | null
  mastery_level: number
  difficulty: Difficulty
  mastered_at: string | null
  created_at: string
  updated_at: string
}

export interface MistakeInput {
  content: string
  subject_id: number
  answer?: string | null
  error_reason?: string | null
  tags?: string[]
  image_id?: string | null
  difficulty?: Difficulty
}

/** 某一掌握等级的题数 */
export interface LevelCount {
  level: number
  count: number
}

/** 单个学科的统计（只包含有题的学科） */
export interface SubjectStats {
  subject_id: number
  name: string
  total: number
  mastered_count: number
  levels: LevelCount[]
}

/** 全库统计：掌握率由前端按 count 计算，接口只给计数 */
export interface Stats {
  total: number
  mastered_count: number
  unmastered_count: number
  levels: LevelCount[]
  subjects: SubjectStats[]
}

/** 批量清理里被保留的错题 */
export interface SkippedMistake {
  id: number
  mastery_level: number
  reason: string
}

export type TrendPeriod = 'day' | 'week' | 'month'

/** 趋势图的一个时间桶 */
export interface TrendPoint {
  date: string
  label: string
  total: number
  new_count: number
}

/** 按日/周/月聚合的错题趋势，points 连续且已补零 */
export interface Trend {
  period: TrendPeriod
  start: string
  end: string
  points: TrendPoint[]
}

export interface BatchDeleteResult {
  deleted_ids: number[]
  skipped: SkippedMistake[]
}

/** 手工组卷请求：标题必填，题目按列表顺序提交 */
export interface PaperInput {
  title: string
  class_name?: string
  exam_date?: string | null
  mistake_ids: number[]
}

/** 试卷历史记录：题目内容保存在快照里，列表只给元信息 */
export interface PaperSummary {
  id: number
  title: string
  class_name: string
  exam_date: string
  created_at: string
  question_count: number
}

export interface Page<T> {
  items: T[]
  total: number
  page: number
  page_size: number
  /** 不受筛选影响的错题总数，容量提醒用 */
  overall_total: number
}
