import type { Metadata } from 'next'
import { GeistSans } from 'geist/font/sans'
import { GeistMono } from 'geist/font/mono'
import './globals.css'

export const metadata: Metadata = {
  metadataBase: new URL('https://vidurai.ai'),
  alternates: {
    canonical: '/',
  },
  title: 'Vidurai — Your AI agents should remember your project',
  description: 'Local-first project continuity, protected ADR decisions, governance controls, and reversible memory lifecycle for AI coding agents.',
  keywords: ['Vidurai', 'AI coding agents', 'local-first memory', 'MCP gateway', 'SQLite', 'project continuity'],
  icons: {
    icon: '/vidurai-mark.svg',
    shortcut: '/favicon.ico',
  },
  openGraph: {
    title: 'Vidurai — Persistent continuity for AI coding agents',
    description: 'Local-first project continuity, protected decisions, governance, and reversible memory lifecycle.',
    type: 'website',
    url: 'https://vidurai.ai',
    siteName: 'Vidurai',
    images: [{ url: '/logo.jpg', width: 1200, height: 630, alt: 'Vidurai' }],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Vidurai — Persistent continuity for AI coding agents',
    description: 'Local-first project continuity, protected decisions, governance, and reversible memory lifecycle.',
    images: ['/logo.jpg'],
  },
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" className={`${GeistSans.variable} ${GeistMono.variable} dark`}>
      <body className="min-h-screen flex flex-col bg-v-bg text-v-text">
        {children}
      </body>
    </html>
  )
}
