import { createContext } from 'react'
import type { User } from '../api/client'

export interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string) => Promise<void>
  register: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  forget: () => void
}

export const AuthContext = createContext<AuthState | null>(null)
