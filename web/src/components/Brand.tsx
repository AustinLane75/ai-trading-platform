import { useId } from 'react'
import { Link } from 'react-router-dom'
import { SITE_NAME, TAGLINE } from '../lib/site'

/** The LaneX mark ("Velocity"): a rising arrow cuts through the X, with speed lines
 * behind it. Same drawing as /favicon.svg. */
export function BrandMark({ size = 18 }: { size?: number }) {
  const uid = useId().replace(/:/g, '')
  const tile = `lx-tile-${uid}`
  const arrow = `lx-arrow-${uid}`
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} aria-hidden className="shrink-0">
      <defs>
        <linearGradient id={tile} x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#0b1b46" />
          <stop offset="1" stopColor="#1e40af" />
        </linearGradient>
        <linearGradient id={arrow} x1="0" y1="1" x2="1" y2="0">
          <stop offset="0" stopColor="#22d3ee" />
          <stop offset="1" stopColor="#a3e635" />
        </linearGradient>
      </defs>
      <rect width="64" height="64" rx="15" fill={`url(#${tile})`} />
      <path
        d="M19 19 45 45"
        stroke="#fff"
        strokeOpacity=".28"
        strokeWidth="7"
        strokeLinecap="round"
      />
      <path
        d="M9 40 15 34M12 50 18 44M20 54 24 50"
        stroke="#22d3ee"
        strokeOpacity=".7"
        strokeWidth="3"
        strokeLinecap="round"
      />
      <path d="M18 47 46 19" stroke={`url(#${arrow})`} strokeWidth="7" strokeLinecap="round" />
      <path
        d="M31 17h17v17"
        fill="none"
        stroke="#a3e635"
        strokeWidth="7"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  )
}

/** "Lane" in ink, "X" in the cyan-to-lime gradient of the mark, so it reads as Lane X. */
export function Wordmark({ className = '' }: { className?: string }) {
  return (
    <span className={`font-semibold tracking-tight ${className}`}>
      Lane
      <span className="bg-gradient-to-br from-[#06b6d4] to-[#84cc16] bg-clip-text pr-px text-transparent">
        X
      </span>
    </span>
  )
}

/** Small logo for top bars: links home. */
export function Logo() {
  return (
    <Link to="/" aria-label={SITE_NAME} className="inline-flex items-center gap-2 text-[15px]">
      <BrandMark size={18} />
      <Wordmark />
    </Link>
  )
}

/** Large logo with the tagline, for the sign-in page. */
export function BrandLockup() {
  return (
    <div className="flex flex-col items-center gap-2 text-center">
      <Link to="/" aria-label={SITE_NAME} className="inline-flex items-center gap-3">
        <BrandMark size={40} />
        <Wordmark className="text-[32px] leading-none" />
      </Link>
      <p className="text-ink-muted">{TAGLINE}</p>
    </div>
  )
}
