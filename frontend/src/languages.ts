import type { Language } from './api'

export const LANGUAGES: Record<Language, { name: string; main: string; code: string[]; headers: string[] }> = {
  python: { name: 'Python', main: 'main.py', code: ['.py'], headers: [] },
  c: { name: 'C', main: 'main.c', code: ['.c'], headers: ['.h'] },
  cpp: { name: 'C++', main: 'main.cpp', code: ['.cpp', '.cc', '.cxx'], headers: ['.h', '.hpp', '.hh'] },
  java: { name: 'Java', main: 'Main.java', code: ['.java'], headers: [] },
  csharp: { name: 'C#', main: 'Program.cs', code: ['.cs'], headers: [] },
}

export const EXTRAS = ['.txt', '.md', '.csv']

export const extension = (name: string) => name.slice(name.lastIndexOf('.')).toLowerCase()

export const languageOf = (name: string): Language | undefined =>
  (Object.keys(LANGUAGES) as Language[]).find((key) => LANGUAGES[key].code.includes(extension(name)))

export function fileSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} ไบต์`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
