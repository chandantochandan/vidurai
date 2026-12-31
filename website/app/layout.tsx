import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  metadataBase: new URL('https://vidurai.ai'),
  alternates: {
    canonical: '/',
  },
  title: 'Vidurai — Local-First Context Intelligence & Governance Platform',
  description: 'Vidurai v3.0.0-beta.1 gives Claude, Codex, Cursor, and local LLMs persistent, decision-aware, evidence-backed project context—stored locally on SQLite WAL schema v15 with zero mandatory cloud or LLM.',
  keywords: ['Vidurai', 'local-first AI memory', 'context intelligence', 'MCP gateway', 'developer tools', 'ADR decisions', 'strategic forgetting', 'Vismriti'],
  authors: [{ name: 'Chandan' }],
  icons: {
    icon: '/vidurai-mark.svg',
    shortcut: '/favicon.ico',
    apple: '/kosha-icon.png',
  },
  openGraph: {
    title: 'Vidurai — Local-First Context Intelligence & Governance Platform',
    description: 'Persistent project continuity, structured ADR decisions, 31-tool permissioned MCP gateway, and reversible Vismriti 3.0 archival—100% local.',
    type: 'website',
    url: 'https://vidurai.ai',
    siteName: 'Vidurai',
    images: [
      {
        url: '/logo.jpg',
        width: 1200,
        height: 630,
        alt: 'Vidurai — Local-First Context Intelligence & Governance Platform',
      },
    ],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Vidurai — Local-First Context Intelligence & Governance Platform',
    description: 'Local-first project continuity, ADR governance, 31-tool MCP gateway, and reversible Vismriti 3.0 lifecycle.',
    images: ['/logo.jpg'],
  },
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" className="dark">
      <body className="min-h-screen flex flex-col bg-vidurai-canvas text-vidurai-text">
        {children}
      </body>
    </html>
  )
}
