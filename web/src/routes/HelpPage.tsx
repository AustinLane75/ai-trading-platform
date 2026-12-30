import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { linkClass } from '../components/Panel'
import { PublicPage } from '../components/PublicChrome'
import { CONTACT_EMAIL } from '../lib/site'
import { useTitle } from '../lib/useTitle'

type Topic = { title: string; items: { q: string; a: ReactNode }[] }

const TOPICS: Topic[] = [
  {
    title: 'Getting started',
    items: [
      {
        q: 'What do I do first?',
        a: 'Open the Strategy Builder and describe an idea in your own words. Save it, run a backtest on it, and read its report card. The checklist on your dashboard walks you through it.',
      },
      {
        q: 'Do I need a brokerage account?',
        a: 'No. LaneX runs on a paper (practice) account with simulated money and real market prices. You can’t lose real money here.',
      },
    ],
  },
  {
    title: 'Strategies and grades',
    items: [
      {
        q: 'How does the AI turn my words into a strategy?',
        a: 'It reads your description and fills in clear rules: what to buy, when to buy, and when to sell. You can see and change every rule before you save it. The AI never trades on its own.',
      },
      {
        q: 'What does the grade mean?',
        a: 'Each strategy gets a grade from A to F based on its backtest: its return against simply holding the S&P 500, its worst drop, whether it held up on data it was never tuned on, and how many trades it was tested on. A strategy that loses to the S&P 500 can’t score above a C.',
      },
      {
        q: 'Why did my idea get a bad grade?',
        a: 'Most trading ideas don’t beat holding the market once trading costs are included. A low grade is the honest answer, and it’s better to learn that on practice money. The report card lists the reasons.',
      },
    ],
  },
  {
    title: 'Backtests',
    items: [
      {
        q: 'What is a backtest?',
        a: 'It replays your strategy on years of past prices to see what would have happened. LaneX includes trading costs and price slippage, and holds back the most recent stretch of data as an unseen test.',
      },
      {
        q: 'If a backtest did well, will the strategy make money?',
        a: 'Not necessarily. Past and simulated results don’t guarantee future returns. That’s why LaneX keeps comparing live paper results with the test and tells you when a strategy drifts off track.',
      },
    ],
  },
  {
    title: 'Paper trading and safety',
    items: [
      {
        q: 'When does a strategy trade?',
        a: 'Once you switch it on, it checks its rules during US market hours and places orders in your paper account. Every buy and sell is listed with the rules that triggered it.',
      },
      {
        q: 'How do I stop everything at once?',
        a: 'Use the kill switch in Settings. It stops every strategy from placing new orders. You can also pause one strategy from the Strategies page.',
      },
      {
        q: 'What are the safety limits?',
        a: 'In Settings you set the most a single trade can be, how much can be invested at once, and a daily loss limit. A separate safety check enforces them on every order, whatever the strategy or the AI says.',
      },
    ],
  },
  {
    title: 'Your account',
    items: [
      {
        q: 'How do I change my password or see where I’m signed in?',
        a: 'Both are under “Your account” in Settings. Changing your password signs you out everywhere else.',
      },
      {
        q: 'How do I delete my account?',
        a: 'In Settings, under “Your account”. It permanently removes your account and everything in it.',
      },
    ],
  },
]

/** How-to answers, readable with or without an account. */
export function HelpPage() {
  useTitle('Help')
  return (
    <PublicPage>
      <article className="text-[14px]">
        <h1 className="text-[28px] font-semibold tracking-tight">Help</h1>
        <p className="mt-2 text-[15px] leading-relaxed text-ink-muted">
          Short answers to common questions. Tap a question to open it.
        </p>
        {TOPICS.map((topic) => (
          <section key={topic.title} className="mt-8" aria-labelledby={slug(topic.title)}>
            <h2 id={slug(topic.title)} className="text-[17px] font-semibold">
              {topic.title}
            </h2>
            <div className="mt-2 divide-y divide-line border-y border-line">
              {topic.items.map((item) => (
                <details key={item.q} className="group py-3">
                  <summary className="cursor-pointer list-none font-medium marker:hidden [&::-webkit-details-marker]:hidden">
                    <span
                      className="mr-2 inline-block text-accent transition-transform group-open:rotate-90"
                      aria-hidden
                    >
                      ›
                    </span>
                    {item.q}
                  </summary>
                  <p className="mt-2 pl-4 leading-relaxed text-ink-muted">{item.a}</p>
                </details>
              ))}
            </div>
          </section>
        ))}
        <p className="mt-8 text-ink-muted">
          Still stuck?{' '}
          {CONTACT_EMAIL ? (
            <>
              Email{' '}
              <a className={linkClass} href={`mailto:${CONTACT_EMAIL}`}>
                {CONTACT_EMAIL}
              </a>
              .
            </>
          ) : (
            <>Reach us through the contact address in the footer.</>
          )}{' '}
          See also our{' '}
          <Link className={linkClass} to="/privacy">
            privacy policy
          </Link>{' '}
          and{' '}
          <Link className={linkClass} to="/terms">
            terms
          </Link>
          .
        </p>
      </article>
    </PublicPage>
  )
}

function slug(text: string) {
  return text.toLowerCase().replace(/[^a-z]+/g, '-')
}
