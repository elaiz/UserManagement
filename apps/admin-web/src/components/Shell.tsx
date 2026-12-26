import type { ReactNode } from "react"

export function Shell({ children }: { children: ReactNode }) {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background px-6">
      <h1 className="text-4xl font-bold tracking-tight">UserManagement</h1>
      {children}
    </main>
  )
}
