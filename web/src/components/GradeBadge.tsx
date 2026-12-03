import type { Grade } from '../api/client'

const TONE: Record<Grade, string> = {
  A: 'border-gain text-gain',
  B: 'border-gain text-gain',
  C: 'border-paper text-paper',
  D: 'border-loss text-loss',
  F: 'border-loss text-loss',
}

/** A report-card letter in a square, like a rating stamp. */
export function GradeBadge({ grade, size = 'md' }: { grade: Grade; size?: 'sm' | 'md' | 'lg' }) {
  const box =
    size === 'lg'
      ? 'h-12 w-12 text-[26px]'
      : size === 'md'
        ? 'h-7 w-7 text-[15px]'
        : 'h-5 w-5 text-[11px]'
  return (
    <span
      role="img"
      aria-label={`Grade ${grade}`}
      className={`inline-grid shrink-0 place-items-center border-2 font-semibold leading-none ${box} ${TONE[grade]}`}
    >
      {grade}
    </span>
  )
}
