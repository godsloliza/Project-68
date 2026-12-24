import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { cpp } from '@codemirror/lang-cpp'
import { java } from '@codemirror/lang-java'
import { python } from '@codemirror/lang-python'
import { bracketMatching, HighlightStyle, indentOnInput, indentUnit, StreamLanguage, syntaxHighlighting } from '@codemirror/language'
import { csharp } from '@codemirror/legacy-modes/mode/clike'
import { Compartment, EditorState, type Extension } from '@codemirror/state'
import { Decoration, drawSelection, EditorView, highlightActiveLine, keymap, lineNumbers } from '@codemirror/view'
import { tags } from '@lezer/highlight'
import { useEffect, useRef } from 'react'
import type { Language } from '../api'

const LANGUAGE: Record<Language, () => Extension> = {
  python,
  c: cpp,
  cpp,
  java,
  csharp: () => StreamLanguage.define(csharp),
}

// ทุกสีมี contrast กับพื้นขาวอย่างน้อย 4.5:1
const colours = HighlightStyle.define([
  { tag: [tags.keyword, tags.modifier, tags.operatorKeyword], color: '#17594a', fontWeight: '600' },
  { tag: [tags.string, tags.character], color: '#8a4b00' },
  { tag: [tags.number, tags.bool, tags.null, tags.atom], color: '#1b5178' },
  { tag: tags.comment, color: '#5a6a64' },
  { tag: [tags.typeName, tags.className, tags.standard(tags.name)], color: '#6a3578' },
  { tag: [tags.function(tags.variableName), tags.function(tags.propertyName)], color: '#1b5178' },
  { tag: [tags.meta, tags.processingInstruction], color: '#6a3578' },
])

const theme = EditorView.theme({
  '&': { fontSize: '0.9375rem' },
  '.cm-scroller': { fontFamily: 'var(--mono)', lineHeight: '1.7', maxHeight: '70vh' },
  '.cm-content': { padding: '0.75rem 0', minHeight: '11rem' },
  '.cm-gutters': { backgroundColor: '#f0f5f2', color: '#5a6a64', borderRight: '1px solid var(--line-strong)' },
  '.cm-lineNumbers .cm-gutterElement': { padding: '0 0.75rem 0 1rem', minWidth: '3.25rem' },
  '.cm-line': { padding: '0 1rem' },
  '.cm-target': { backgroundColor: 'var(--amber-soft)', boxShadow: 'inset 3px 0 var(--focus)' },
  '.cm-activeLine': { backgroundColor: '#f2f7f4' },
  '&.cm-focused': { outline: '3px solid var(--focus)', outlineOffset: '-3px' },
})

interface Props {
  label: string
  value: string
  language?: Language
  /** ไม่ส่ง onChange คือดูอย่างเดียว */
  onChange?: (value: string) => void
  /** บรรทัดที่ให้เลื่อนไปและเน้น ส่ง object ใหม่ทุกครั้งที่กด */
  target?: { line: number } | null
}

const marks = new Compartment()

export default function CodeEditor({ label, value, language, onChange, target }: Props) {
  const host = useRef<HTMLDivElement>(null)
  const editor = useRef<EditorView>(null)
  const change = useRef(onChange)
  const text = useRef(value)
  const readOnly = !onChange

  useEffect(() => {
    change.current = onChange
    text.current = value
  })

  useEffect(() => {
    const view = new EditorView({
      parent: host.current!,
      doc: text.current,
      extensions: [
        lineNumbers(),
        drawSelection(),
        syntaxHighlighting(colours),
        theme,
        marks.of([]),
        language ? LANGUAGE[language]() : [],
        readOnly
          ? [
              EditorState.readOnly.of(true),
              EditorView.editable.of(false),
              EditorView.contentAttributes.of({ 'aria-label': label, 'aria-readonly': 'true', tabindex: '0' }),
            ]
          : [
              history(),
              indentOnInput(),
              bracketMatching(),
              highlightActiveLine(),
              indentUnit.of('    '),
              keymap.of([...defaultKeymap, ...historyKeymap, indentWithTab]),
              EditorView.contentAttributes.of({ 'aria-label': label }),
              EditorView.updateListener.of((update) => {
                if (update.docChanged) change.current?.(update.state.doc.toString())
              }),
            ],
      ],
    })
    editor.current = view
    return () => view.destroy()
  }, [label, language, readOnly])

  useEffect(() => {
    const view = editor.current
    if (!view || !target || target.line > view.state.doc.lines) return
    const { from } = view.state.doc.line(target.line)
    const mark = Decoration.set(Decoration.line({ class: 'cm-target' }).range(from))
    view.dispatch({
      selection: { anchor: from },
      effects: [marks.reconfigure(EditorView.decorations.of(mark)), EditorView.scrollIntoView(from, { y: 'center' })],
    })
    view.contentDOM.focus({ preventScroll: true })
  }, [target])

  return <div ref={host} className="code-host" />
}
