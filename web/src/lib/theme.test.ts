import { afterEach, describe, expect, it, vi } from 'vitest'
import { applyStoredTheme, getThemePreference, setThemePreference } from './theme'

function mockSystem(dark: boolean) {
  vi.stubGlobal('matchMedia', () => ({ matches: dark, addEventListener: () => undefined }))
  window.matchMedia = globalThis.matchMedia
}

afterEach(() => {
  vi.unstubAllGlobals()
  localStorage.clear()
})

describe('theme', () => {
  it('follows the system setting by default', () => {
    mockSystem(false)
    applyStoredTheme()
    expect(getThemePreference()).toBe('system')
    expect(document.documentElement.dataset.theme).toBe('light')

    mockSystem(true)
    applyStoredTheme()
    expect(document.documentElement.dataset.theme).toBe('dark')
  })

  it('remembers an explicit choice over the system setting', () => {
    mockSystem(true)
    setThemePreference('light')
    applyStoredTheme()
    expect(getThemePreference()).toBe('light')
    expect(document.documentElement.dataset.theme).toBe('light')

    setThemePreference('system')
    expect(document.documentElement.dataset.theme).toBe('dark')
  })
})
