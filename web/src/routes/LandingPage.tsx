import {
  BadgeCheck,
  ChartLine,
  HeartPulse,
  MessageSquareText,
  ShieldCheck,
  Wallet,
} from 'lucide-react'
import { useEffect, useState } from 'react'
import type { FormEvent, ReactNode } from 'react'
import { api } from '../api/client'
import type { WaitlistInterest } from '../api/client'
import { GradeBadge } from '../components/GradeBadge'
import { inputClass, primaryButtonClass } from '../components/Panel'
import { PublicFooter, PublicHeader } from '../components/PublicChrome'
import { useTitle } from '../lib/useTitle'
import { INTERESTS } from '../lib/waitlist'

const FEATURES: { Icon: typeof BadgeCheck; title: string; body: string }[] = [
  {
    Icon: BadgeCheck,
    title: 'A report card for every strategy',
    body: 'Each strategy gets a grade from A to F, with the reasons spelled out. A strategy that loses to simply holding the S&P 500 can never score above a C.',
  },
  {
    Icon: HeartPulse,
    title: '“Is it still working?”',
    body: 'Once a strategy is running, we keep comparing its real results with its test results and tell you in plain words when it starts drifting off track.',
  },
  {
    Icon: MessageSquareText,
    title: 'Every trade explained',
    body: 'Click any buy or sell to see exactly which rules fired and why. The AI writes a short explanation in plain English, never jargon.',
  },
  {
    Icon: ShieldCheck,
    title: 'Safety limits the AI can’t override',
    body: 'You set the maximum size of a trade, how much can be invested at once and a daily loss limit. A separate safety check enforces them, plus a one-click stop button.',
  },
  {
    Icon: ChartLine,
    title: 'Honest tests, not cherry-picked charts',
    body: 'Backtests include trading costs and hold back the most recent stretch of data the strategy has never seen, so you see how it does on fresh data.',
  },
  {
    Icon: Wallet,
    title: 'Practice with simulated money',
    body: 'Everything runs on a paper account with pretend money and real market prices. Learn what works before a single real dollar is involved.',
  },
]

const STEPS: { title: string; body: string }[] = [
  {
    title: 'Describe your idea',
    body: 'Type it the way you’d say it, like “buy big tech stocks after three down days in a row”. The AI turns it into clear rules you can adjust.',
  },
  {
    title: 'See if it would have worked',
    body: 'We test it on years of real prices against the S&P 500, then grade it. If an idea doesn’t hold up, we tell you so.',
  },
  {
    title: 'Run it and keep watch',
    body: 'Switch it on and it trades your paper account during market hours. You get a daily briefing and a weekly coach review.',
  },
]

const FAQ: { q: string; a: ReactNode }[] = [
  {
    q: 'Is this real money?',
    a: 'No. Everything runs on a paper (practice) account with simulated money and real market prices. Nothing you do here can lose real money.',
  },
  {
    q: 'Does it cost anything?',
    a: 'Joining the waitlist is free and needs no card. We’ll share pricing before anything opens up, and there’s no obligation.',
  },
  {
    q: 'Is this financial advice?',
    a: 'No. It’s a tool for testing and running your own strategies. Past and simulated results don’t guarantee future returns.',
  },
  {
    q: 'What will you do with my email?',
    a: 'We’ll only use it to tell you when you can get in. No sharing, no selling, and you can ask us to remove it any time.',
  },
]

/** The public front page: what the product is, why it's different, and a waitlist. */
export function LandingPage() {
  useTitle(null)
  return (
    <div className="min-h-full bg-surface">
      <PublicHeader />

      <main>
        <section className="border-b border-line bg-panel">
          <div className="mx-auto grid max-w-[1100px] items-center gap-10 px-4 py-14 md:grid-cols-[1.1fr_1fr] md:py-20">
            <div>
              <p className="mb-3 text-[11px] font-semibold uppercase tracking-[0.12em] text-accent">
                Early access waitlist
              </p>
              <h1 className="text-[34px] font-semibold leading-[1.1] tracking-tight md:text-[44px]">
                Find out if your trading idea actually works.
              </h1>
              <p className="mt-4 max-w-[520px] text-[16px] leading-relaxed text-ink-muted">
                Describe an idea in plain English. We test it honestly against the S&amp;P 500,
                grade it from A to F, and run it on a practice account, explaining every trade along
                the way.
              </p>
              <div id="join" className="mt-7 max-w-[480px] scroll-mt-16">
                <WaitlistForm />
              </div>
            </div>
            <SampleReportCard />
          </div>
        </section>

        <section aria-labelledby="why" className="border-b border-line">
          <div className="mx-auto max-w-[1100px] px-4 py-14">
            <h2 id="why" className="text-[22px] font-semibold tracking-tight">
              Why it’s different
            </h2>
            <p className="mt-1 text-ink-muted">
              Most trading apps show you the wins. We show you whether a strategy is any good.
            </p>
            <div className="mt-6 grid gap-px border border-line bg-line sm:grid-cols-2 lg:grid-cols-3">
              {FEATURES.map(({ Icon, title, body }) => (
                <div key={title} className="bg-panel p-5">
                  <Icon aria-hidden size={20} className="text-accent" />
                  <h3 className="mt-3 text-[15px] font-semibold">{title}</h3>
                  <p className="mt-1.5 leading-relaxed text-ink-muted">{body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section aria-labelledby="how" className="border-b border-line bg-panel">
          <div className="mx-auto max-w-[1100px] px-4 py-14">
            <h2 id="how" className="text-[22px] font-semibold tracking-tight">
              How it works
            </h2>
            <ol className="mt-6 grid gap-6 md:grid-cols-3">
              {STEPS.map((step, i) => (
                <li key={step.title} className="border-t-2 border-accent pt-4">
                  <span className="num text-[12px] font-semibold text-accent">Step {i + 1}</span>
                  <h3 className="mt-1 text-[15px] font-semibold">{step.title}</h3>
                  <p className="mt-1.5 leading-relaxed text-ink-muted">{step.body}</p>
                </li>
              ))}
            </ol>
          </div>
        </section>

        <section aria-labelledby="faq" className="border-b border-line">
          <div className="mx-auto grid max-w-[1100px] gap-8 px-4 py-14 md:grid-cols-[1fr_1.4fr]">
            <div>
              <h2 id="faq" className="text-[22px] font-semibold tracking-tight">
                Questions
              </h2>
              <p className="mt-1 text-ink-muted">The short, honest answers.</p>
              <a
                href="#join"
                className={`${primaryButtonClass} mt-5 inline-flex h-9 items-center px-4`}
              >
                Join the waitlist
              </a>
            </div>
            <dl className="divide-y divide-line border-y border-line">
              {FAQ.map((item) => (
                <div key={item.q} className="py-4">
                  <dt className="font-semibold">{item.q}</dt>
                  <dd className="mt-1 leading-relaxed text-ink-muted">{item.a}</dd>
                </div>
              ))}
            </dl>
          </div>
        </section>
      </main>

      <PublicFooter />
      <StickyJoin />
    </div>
  )
}

/** On phones, a signup button pinned to the bottom once the form has scrolled away. */
function StickyJoin() {
  const [show, setShow] = useState(false)
  useEffect(() => {
    const target = document.getElementById('join')
    if (!target || typeof IntersectionObserver === 'undefined') return
    const observer = new IntersectionObserver(([entry]) =>
      setShow(!entry.isIntersecting && entry.boundingClientRect.top < 0),
    )
    observer.observe(target)
    return () => observer.disconnect()
  }, [])
  if (!show) return null
  return (
    <div className="fixed inset-x-0 bottom-0 z-20 border-t border-line bg-panel-2 p-3 sm:hidden">
      <a
        href="#join"
        className={`${primaryButtonClass} flex h-10 w-full items-center justify-center`}
      >
        Join the waitlist
      </a>
    </div>
  )
}

/** Email signup. The hidden "website" field catches simple bots: people never see it. */
function WaitlistForm() {
  const [email, setEmail] = useState('')
  const [interest, setInterest] = useState<WaitlistInterest | ''>('')
  const [website, setWebsite] = useState('')
  const [state, setState] = useState<
    | { kind: 'idle' }
    | { kind: 'busy' }
    | { kind: 'done'; text: string }
    | { kind: 'error'; text: string }
  >({ kind: 'idle' })

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    setState({ kind: 'busy' })
    try {
      const result = await api.joinWaitlist(email.trim(), interest || null, website)
      setState({ kind: 'done', text: result.message })
    } catch (err) {
      setState({
        kind: 'error',
        text: err instanceof Error ? err.message : 'Something went wrong. Please try again.',
      })
    }
  }

  if (state.kind === 'done') {
    return (
      <p role="status" className="border border-gain/50 bg-gain/10 px-4 py-3 text-[14px] text-ink">
        {state.text}
      </p>
    )
  }

  return (
    <form onSubmit={onSubmit} aria-label="Join the waitlist" className="space-y-2.5">
      <div className="flex flex-col gap-2 sm:flex-row">
        <label htmlFor="waitlist-email" className="sr-only">
          Email address
        </label>
        <input
          id="waitlist-email"
          className={`${inputClass} h-10 w-full text-[14px] sm:flex-1`}
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <button
          type="submit"
          disabled={state.kind === 'busy'}
          className={`${primaryButtonClass} h-10 px-5 text-[14px]`}
        >
          {state.kind === 'busy' ? 'Joining…' : 'Join the waitlist'}
        </button>
      </div>
      <label className="flex flex-col gap-1 text-[12px] text-ink-muted sm:flex-row sm:items-center sm:gap-2">
        What interests you most? (optional)
        <select
          className={`${inputClass} h-8 text-[13px] sm:flex-1`}
          value={interest}
          onChange={(e) => setInterest(e.target.value as WaitlistInterest | '')}
        >
          <option value="">Choose one</option>
          {INTERESTS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>
      </label>
      <div aria-hidden className="absolute -left-[9999px] h-px w-px overflow-hidden">
        <label>
          Website
          <input
            tabIndex={-1}
            autoComplete="off"
            value={website}
            onChange={(e) => setWebsite(e.target.value)}
          />
        </label>
      </div>
      {state.kind === 'error' && (
        <p role="alert" className="text-loss">
          {state.text}
        </p>
      )}
      <p className="text-[12px] text-ink-muted">
        Free to join, no card needed. We’ll only email you about getting in.
      </p>
    </form>
  )
}

/** A static picture of the product's report card, so visitors see what they'd get. */
function SampleReportCard() {
  const rows: [string, string, string][] = [
    ['Beat the S&P 500', 'Yes, by 6.1%', 'text-gain'],
    ['Held up on unseen data', 'Yes', 'text-gain'],
    ['Worst drop', '−8.4%', 'text-ink'],
    ['Trades tested', '42', 'text-ink'],
  ]
  return (
    <figure
      aria-label="Example report card"
      className="border border-line-strong bg-panel shadow-[0_18px_40px_-24px_rgba(0,0,0,0.35)]"
    >
      <div className="flex h-8 items-center justify-between border-b border-line bg-panel-2 px-3">
        <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-muted">
          Report card
        </span>
        <span className="text-[11px] text-ink-muted">Example</span>
      </div>
      <div className="flex items-center gap-4 border-b border-line p-4">
        <GradeBadge grade="B" size="lg" />
        <div>
          <p className="text-[15px] font-semibold">Big tech dip buyer</p>
          <p className="text-ink-muted">
            Buys dips after 3 down days in an uptrend, sells on strength or after 20 days
          </p>
        </div>
      </div>
      <dl className="divide-y divide-line">
        {rows.map(([label, value, tone]) => (
          <div key={label} className="flex justify-between gap-4 px-4 py-2">
            <dt className="text-ink-muted">{label}</dt>
            <dd className={`num ${tone}`}>{value}</dd>
          </div>
        ))}
      </dl>
      <figcaption className="border-t border-line bg-panel-2 px-4 py-3">
        <span className="font-semibold text-gain">On track:</span>{' '}
        <span className="text-ink-muted">
          Paper trading results over the last 3 weeks match what the test predicted.
        </span>
      </figcaption>
    </figure>
  )
}
