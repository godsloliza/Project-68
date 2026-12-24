import { defaultKeymap, history, historyKeymap, indentWithTab } from '@codemirror/commands'
import { cpp } from '@codemirror/lang-cpp'
import { java } from '@codemirror/lang-java'
import { python } from '@codemirror/lang-python'
import { bracketMatching, HighlightStyle, indentOnInput, indentUnit, StreamLanguage, syntaxHighlighting } from '@codemirror/language'
import { csharp } from '@codemirror/legacy-modes/mode/clike'
import { Compartment, EditorState, type Extension } from '@codemirror/state'
import { Decoration, drawSelection, EditorView, gutter, GutterMarker, highlightActiveLine, keymap, lineNumbers } from '@codemirror/view'
import { tags } from '@lezer/highlight'
import { useEffect, useRef } from 'react'
import type { Language } from '../api'
import type { Block } from '../similarity'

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
  /** ส่วนที่ตรงกับโค้ดของอีกคน กดเพื่อไปยังส่วนเดียวกัน */
  blocks?: Block[]
  current?: number
  onBlock?: (id: number, line: number) => void
  /** บรรทัดบนสุดที่ผู้ใช้เลื่อนไป และบรรทัดที่ให้เลื่อนตาม */
  onScrollLine?: (line: number) => void
  follow?: { line: number }
}

class BlockLabel extends GutterMarker {
  readonly id: number
  constructor(id: number) {
    super()
    this.id = id
  }
  eq(other: BlockLabel) {
    return other.id === this.id
  }
  toDOM() {
    return document.createTextNode(String(this.id))
  }
}

const TONES = 6
const blockAt = (blocks: Block[], line: number) => blocks.find((block) => block.start <= line && line <= block.end)

function paint(blocks: Block[], current?: number): Extension {
  return [
    EditorView.decorations.of((view) => {
      const { doc } = view.state
      const lines = []
      for (let number = 1; number <= doc.lines; number++) {
        const block = blockAt(blocks, number)
        if (block) lines.push(Decoration.line({ class: `cm-match tone-${block.id % TONES}${block.id === current ? ' current' : ''}` }).range(doc.line(number).from))
      }
      return Decoration.set(lines)
    }),
    gutter({
      class: 'cm-blocks',
      lineMarker: (view, line) => {
        const block = blocks.find((item) => item.start === view.state.doc.lineAt(line.from).number)
        return block ? new BlockLabel(block.id) : null
      },
      initialSpacer: () => new BlockLabel(blocks.length),
    }),
  ]
}

const marks = new Compartment()
const matches = new Compartment()
const NONE: Block[] = []

export default function CodeEditor({ label, value, language, onChange, target, blocks = NONE, current, onBlock, onScrollLine, follow }: Props) {
  const host = useRef<HTMLDivElement>(null)
  const editor = useRef<EditorView>(null)
  const change = useRef(onChange)
  const text = useRef(value)
  const compare = useRef({ blocks, onBlock, onScrollLine })
  const readOnly = !onChange

  useEffect(() => {
    change.current = onChange
    text.current = value
    compare.current = { blocks, onBlock, onScrollLine }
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
        matches.of([]),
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
    // เฉพาะการเลื่อนของผู้ใช้ในฝั่งนี้ ไม่รวมการเลื่อนตามอีกฝั่ง
    let own = -Infinity
    const mine = () => { own = performance.now() }
    const scroll = () => {
      if (performance.now() - own > 600) return
      mine()
      const top = view.scrollDOM.getBoundingClientRect().top - view.documentTop
      compare.current.onScrollLine?.(view.state.doc.lineAt(view.lineBlockAtHeight(top).from).number)
    }
    const press = (event: MouseEvent) => {
      const at = view.posAtCoords({ x: event.clientX, y: event.clientY })
      if (at === null || !view.state.selection.main.empty) return
      const line = view.state.doc.lineAt(at).number
      const block = blockAt(compare.current.blocks, line)
      if (!block) return
      own = -Infinity // การเลื่อนที่ค้างอยู่ต้องไม่พาอีกฝั่งออกจากส่วนที่เพิ่งเปิด
      compare.current.onBlock?.(block.id, line)
    }
    if (compare.current.onBlock) {
      for (const name of ['wheel', 'touchmove', 'pointerdown', 'keydown'] as const) view.scrollDOM.addEventListener(name, mine, { passive: true })
      view.scrollDOM.addEventListener('scroll', scroll, { passive: true })
      view.contentDOM.addEventListener('click', press)
    }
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

  useEffect(() => {
    editor.current?.dispatch({ effects: matches.reconfigure(blocks.length ? paint(blocks, current) : []) })
  }, [blocks, current, label, language, readOnly])

  useEffect(() => {
    const view = editor.current
    if (!view || !follow) return
    const line = view.state.doc.line(Math.min(Math.max(follow.line, 1), view.state.doc.lines))
    view.dispatch({ effects: EditorView.scrollIntoView(line.from, { y: 'start' }) })
  }, [follow])

  return <div ref={host} className="code-host" />
}
