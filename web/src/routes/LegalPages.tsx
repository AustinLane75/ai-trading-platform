import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { linkClass } from '../components/Panel'
import { PublicPage } from '../components/PublicChrome'
import { CONTACT_EMAIL, LEGAL_UPDATED } from '../lib/site'
import { useTitle } from '../lib/useTitle'

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-7">
      <h2 className="text-[17px] font-semibold">{title}</h2>
      <div className="mt-2 space-y-2 leading-relaxed text-ink-muted [&_li]:ml-5 [&_li]:list-disc">
        {children}
      </div>
    </section>
  )
}

function Contact() {
  return CONTACT_EMAIL ? (
    <>
      email{' '}
      <a className={linkClass} href={`mailto:${CONTACT_EMAIL}`}>
        {CONTACT_EMAIL}
      </a>
    </>
  ) : (
    <>use the contact address in the footer</>
  )
}

function Doc({ title, intro, children }: { title: string; intro: string; children: ReactNode }) {
  useTitle(title)
  return (
    <PublicPage>
      <article className="text-[14px]">
        <h1 className="text-[28px] font-semibold tracking-tight">{title}</h1>
        <p className="mt-1 text-[12px] text-ink-muted">Last updated {LEGAL_UPDATED}</p>
        <p className="mt-4 text-[15px] leading-relaxed">{intro}</p>
        {children}
      </article>
    </PublicPage>
  )
}

export function PrivacyPage() {
  return (
    <Doc
      title="Privacy policy"
      intro="The short version: we collect only what the product needs to work, we don’t sell it, we don’t run ads or trackers, and you can delete your account and data at any time."
    >
      <Section title="What we collect">
        <ul>
          <li>
            <strong className="text-ink">Waitlist:</strong> your email address and, if you choose
            one, what you’re most interested in.
          </li>
          <li>
            <strong className="text-ink">Account:</strong> your email address and a scrambled
            (hashed) version of your password. We never see or store the password itself.
          </li>
          <li>
            <strong className="text-ink">What you create:</strong> strategies, backtests, the
            decision log, daily briefings and weekly coach reviews.
          </li>
          <li>
            <strong className="text-ink">Sign-in activity:</strong> when you sign in or out, wrong
            password attempts and password changes, with the network (IP) address and browser. This
            lets you spot anyone else trying to get in.
          </li>
        </ul>
      </Section>
      <Section title="Cookies and browser storage">
        <p>
          We use one cookie, which keeps you signed in. It can’t be read by scripts on the page and
          is never used for tracking. Your light or dark theme choice is saved in your browser. We
          don’t use analytics, advertising or tracking cookies.
        </p>
      </Section>
      <Section title="Who else sees it">
        <ul>
          <li>
            <strong className="text-ink">Alpaca</strong> provides market prices, news and the paper
            (simulated) trading account. Orders your strategies place go to Alpaca.
          </li>
          <li>
            <strong className="text-ink">OpenAI</strong> powers the AI features. When you use them,
            we send what that feature needs, such as your strategy description, a summary of your
            paper account or recent headlines. We ask OpenAI not to store these requests. It may
            keep them for a limited time to prevent abuse, under its own policies.
          </li>
        </ul>
        <p>We don’t sell or rent your information, and we don’t share it with advertisers.</p>
      </Section>
      <Section title="How long we keep it">
        <p>
          Account data stays until you delete your account. Waitlist emails are kept until we
          launch, or until you ask us to remove yours.
        </p>
      </Section>
      <Section title="Your choices">
        <ul>
          <li>
            Delete your account at any time from Settings. This permanently removes your account and
            everything listed above from our database.
          </li>
          <li>
            To see what we hold, remove a waitlist email or ask anything else, <Contact />.
          </li>
        </ul>
      </Section>
      <Section title="How we protect it">
        <p>
          Passwords are hashed with Argon2. Sign-in is protected against repeated guessing, and
          connections use HTTPS. Only you can see your strategies and results.
        </p>
      </Section>
      <Section title="Age">
        <p>The service is meant for adults 18 and over.</p>
      </Section>
      <Section title="Changes">
        <p>
          If we change this policy, we’ll update the date above. If the change is significant, we’ll
          let account holders know.
        </p>
      </Section>
    </Doc>
  )
}

export function TermsPage() {
  return (
    <Doc
      title="Terms of use"
      intro="These terms explain what the service is and isn’t. By joining the waitlist or creating an account, you agree to them."
    >
      <Section title="Practice money only">
        <p>
          The service runs on a paper (simulated) trading account. Orders use pretend money with
          real market prices. No real money is invested, and nothing you do here can gain or lose
          real money.
        </p>
      </Section>
      <Section title="Not investment advice">
        <p>
          We are not a broker, investment adviser or financial planner. Nothing on the site, from us
          or from the AI, is a recommendation to buy or sell anything. You decide what strategies to
          build and run.
        </p>
      </Section>
      <Section title="Results are not promises">
        <p>
          Backtests show how rules would have done on past prices. Paper results show how they did
          with simulated orders. Neither guarantees what will happen in the future, and real trading
          has costs and risks that a simulation can’t fully capture.
        </p>
        <p>
          The AI features can make mistakes. Check what they produce before relying on it. The
          safety limits you set always apply, and the AI can’t change them.
        </p>
      </Section>
      <Section title="Your account">
        <ul>
          <li>Keep your password private. You’re responsible for activity on your account.</li>
          <li>Give a real email address, and only create one account for yourself.</li>
          <li>
            Don’t misuse the service: no attempts to break in, overload it, scrape it or get around
            its limits.
          </li>
        </ul>
      </Section>
      <Section title="Availability">
        <p>
          The service is provided as it is, while we build it. Features may change, and it may
          sometimes be unavailable. We may suspend accounts that break these terms.
        </p>
      </Section>
      <Section title="Limits of our responsibility">
        <p>
          To the extent the law allows, we aren’t liable for losses or decisions that come from
          using the service, including decisions you make about real investments elsewhere.
        </p>
      </Section>
      <Section title="Leaving">
        <p>
          You can delete your account at any time from Settings. See the{' '}
          <Link className={linkClass} to="/privacy">
            privacy policy
          </Link>{' '}
          for what that removes.
        </p>
      </Section>
      <Section title="Changes and questions">
        <p>
          If we change these terms, we’ll update the date above. For questions, <Contact />.
        </p>
      </Section>
    </Doc>
  )
}
