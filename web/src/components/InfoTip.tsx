import { Info } from 'lucide-react'
import { useId, useLayoutEffect, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { createPortal } from 'react-dom'
import { GLOSSARY } from '../lib/glossary'
import type { GlossaryKey } from '../lib/glossary'

const WIDTH = 280

/** A small (i) next to a term. Hover, focus or tap shows a plain-English explanation.
 *  The bubble is drawn at the top of the page so table scroll areas can't clip it. */
export function InfoTip({
  text,
  label = 'What does this mean?',
}: {
  text: string
  label?: string
}) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState<{ left: number; top: number; above: boolean } | null>(null)
  const button = useRef<HTMLButtonElement>(null)
  const id = useId()

  useLayoutEffect(() => {
    if (!open || !button.current) return
    const r = button.current.getBoundingClientRect()
    const left = Math.min(
      Math.max(8, r.left + r.width / 2 - WIDTH / 2),
      window.innerWidth - WIDTH - 8,
    )
    const above = r.bottom + 120 > window.innerHeight
    setPos({ left, top: above ? r.top - 6 : r.bottom + 6, above })
  }, [open])

  return (
    <>
      <button
        ref={button}
        type="button"
        aria-label={label}
        aria-describedby={open ? id : undefined}
        aria-expanded={open}
        onMouseEnter={() => setOpen(true)}
        onMouseLeave={() => setOpen(false)}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onClick={(e) => {
          e.preventDefault()
          e.stopPropagation()
          setOpen(true)
        }}
        onKeyDown={(e) => e.key === 'Escape' && setOpen(false)}
        className="inline-grid h-3.5 w-3.5 shrink-0 place-items-center align-[-2px] text-ink-muted hover:text-accent focus-visible:text-accent focus-visible:outline-none"
      >
        <Info size={12} strokeWidth={1.75} aria-hidden />
      </button>
      {open &&
        createPortal(
          <div
            id={id}
            role="tooltip"
            style={{
              position: 'fixed',
              left: pos?.left ?? -9999,
              top: pos?.top ?? -9999,
              width: WIDTH,
              transform: pos?.above ? 'translateY(-100%)' : undefined,
            }}
            className="pointer-events-none z-50 border border-line-strong bg-panel px-2.5 py-2 text-[12px] font-normal normal-case leading-snug tracking-normal text-ink shadow-[0_4px_12px_rgba(0,0,0,0.18)]"
          >
            {text}
          </div>,
          document.body,
        )}
    </>
  )
}

/** A label with its glossary explanation: <Term k="rsi">RSI</Term>. */
export function Term({ k, children }: { k: GlossaryKey; children: ReactNode }) {
  return (
    <span className="inline-flex items-center gap-1">
      {children}
      <InfoTip
        text={GLOSSARY[k]}
        label={`About ${typeof children === 'string' ? children : 'this'}`}
      />
    </span>
  )
}
