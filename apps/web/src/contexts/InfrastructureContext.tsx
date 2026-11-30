import { createContext, useContext, type ReactNode } from 'react'
import {
  useInfrastructureStatus,
  type InfrastructureState,
} from '../hooks/useInfrastructureStatus'

const InfrastructureStatusContext = createContext<InfrastructureState | null>(null)

export function InfrastructureStatusProvider({ children }: { children: ReactNode }) {
  const value = useInfrastructureStatus()
  return (
    <InfrastructureStatusContext.Provider value={value}>
      {children}
    </InfrastructureStatusContext.Provider>
  )
}

export function useInfrastructureContext(): InfrastructureState {
  const value = useContext(InfrastructureStatusContext)
  if (!value) {
    throw new Error()
  }
  return value
}
