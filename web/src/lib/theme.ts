/**
 * Theme preference. "system" (the default) follows the computer's light/dark
 * setting and updates live when it changes. The choice is kept in this browser.
 */
export type ThemePreference = 'system' | 'light' | 'dark'

const KEY = 'atp.theme'
const media = () => window.matchMedia?.('(prefers-color-scheme: dark)')

export function getThemePreference(): ThemePreference {
  const stored = localStorage.getItem(KEY)
  return stored === 'light' || stored === 'dark' ? stored : 'system'
}

function resolve(preference: ThemePreference): 'light' | 'dark' {
  if (preference !== 'system') return preference
  return media()?.matches ? 'dark' : 'light'
}

export function setThemePreference(preference: ThemePreference) {
  if (preference === 'system') localStorage.removeItem(KEY)
  else localStorage.setItem(KEY, preference)
  document.documentElement.dataset.theme = resolve(preference)
}

/** Apply the saved theme now and keep following the system setting while on "system". */
export function applyStoredTheme() {
  document.documentElement.dataset.theme = resolve(getThemePreference())
  media()?.addEventListener('change', () => {
    if (getThemePreference() === 'system')
      document.documentElement.dataset.theme = resolve('system')
  })
}
