import { Link } from 'react-router-dom'
import { buttonClass, primaryButtonClass } from '../components/Panel'
import { PublicPage } from '../components/PublicChrome'
import { useTitle } from '../lib/useTitle'

export function NotFoundPage() {
  useTitle('Page not found')
  return (
    <PublicPage>
      <p className="num text-[13px] font-semibold text-accent">404</p>
      <h1 className="mt-1 text-[28px] font-semibold tracking-tight">This page doesn’t exist</h1>
      <p className="mt-2 max-w-[520px] text-[15px] text-ink-muted">
        The link may be old or mistyped. Nothing is wrong with your account.
      </p>
      <div className="mt-6 flex gap-2">
        <Link to="/" className={`${primaryButtonClass} inline-flex h-9 items-center px-4`}>
          Go to the home page
        </Link>
        <Link to="/login" className={`${buttonClass} inline-flex h-9 items-center px-4`}>
          Sign in
        </Link>
      </div>
    </PublicPage>
  )
}
