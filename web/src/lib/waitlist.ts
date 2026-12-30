import type { WaitlistInterest, WaitlistSignup } from '../api/client'

export const INTERESTS: { value: WaitlistInterest; label: string }[] = [
  { value: 'learning', label: 'Learning how trading strategies work' },
  { value: 'testing_ideas', label: 'Testing my own trading ideas' },
  { value: 'automating', label: 'Letting a strategy trade for me' },
  { value: 'other', label: 'Something else' },
]

export const INTEREST_LABEL: Record<string, string> = {
  ...Object.fromEntries(INTERESTS.map((i) => [i.value, i.label])),
  not_given: 'Didn’t say',
}

export function toCsv(signups: WaitlistSignup[]): string {
  const lines = signups.map((s) => `${s.email},${s.interest ?? ''},${s.created_at}`)
  return ['email,interest,signed_up_at', ...lines].join('\n')
}
