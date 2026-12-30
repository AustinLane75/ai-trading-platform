import { Component } from 'react'
import type { ErrorInfo, ReactNode } from 'react'
import { reportCrash } from '../lib/crash'
import { BrandMark, Wordmark } from './Brand'
import { buttonClass, primaryButtonClass } from './Panel'

type Props = { children: ReactNode }
type State = { failed: boolean }

/**
 * Catches a bug anywhere below it and shows a calm "something went wrong" screen
 * instead of a blank page. React only offers this as a class component.
 */
export class CrashScreen extends Component<Props, State> {
  state: State = { failed: false }

  static getDerivedStateFromError(): State {
    return { failed: true }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    reportCrash(error, info.componentStack ?? undefined)
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="grid min-h-full place-items-center bg-surface px-4 py-16">
        <div role="alert" className="w-full max-w-[460px] border border-line bg-panel p-6">
          {/* Not the linked logo: this screen must work even if the router itself broke. */}
          <span className="inline-flex items-center gap-2 text-[15px]">
            <BrandMark size={18} />
            <Wordmark />
          </span>
          <h1 className="mt-5 text-[22px] font-semibold tracking-tight">Something went wrong</h1>
          <p className="mt-2 leading-relaxed text-ink-muted">
            This page hit a bug. Your account, strategies and paper trades are safe. Reloading
            usually fixes it.
          </p>
          <div className="mt-5 flex flex-wrap gap-2">
            <button
              type="button"
              className={`${primaryButtonClass} h-9 px-4`}
              onClick={() => window.location.reload()}
            >
              Reload the page
            </button>
            <a href="/" className={`${buttonClass} inline-flex h-9 items-center px-4`}>
              Go to the home page
            </a>
          </div>
        </div>
      </div>
    )
  }
}
