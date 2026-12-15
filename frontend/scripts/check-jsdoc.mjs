// 检查前端 API 与格式化模块的导出函数是否都带 JSDoc。
// 只统计导出的函数声明；缺失时打印文件与行号并以退出码 1 结束。
import fs from 'node:fs'
import path from 'node:path'
import ts from 'typescript'

const root = path.resolve(import.meta.dirname, '..', 'src')
const targets = [
  path.join(root, 'format.ts'),
  ...fs
    .readdirSync(path.join(root, 'api'))
    .filter((name) => name.endsWith('.ts'))
    .map((name) => path.join(root, 'api', name)),
]

let total = 0
const missing = []

for (const file of targets) {
  const source = ts.createSourceFile(
    file,
    fs.readFileSync(file, 'utf8'),
    ts.ScriptTarget.Latest,
    true,
  )
  for (const statement of source.statements) {
    if (!ts.isFunctionDeclaration(statement) || !statement.name) continue
    const exported = statement.modifiers?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword)
    if (!exported) continue
    total += 1
    if (ts.getJSDocCommentsAndTags(statement).length === 0) {
      const line = source.getLineAndCharacterOfPosition(statement.getStart()).line + 1
      missing.push(`${path.relative(root, file)}:${line} ${statement.name.text}`)
    }
  }
}

if (missing.length > 0) {
  console.error(`前端导出函数 JSDoc 覆盖率 ${(((total - missing.length) / total) * 100).toFixed(1)}%，缺失：`)
  for (const item of missing) console.error(`  - ${item}`)
  process.exit(1)
}
console.log(`前端导出函数 JSDoc 覆盖率 100%（${total} 个）`)
