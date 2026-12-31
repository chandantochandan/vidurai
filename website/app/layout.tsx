import type { Metadata } from 'next'
import './globals.css'

export const metadata: Metadata = {
  metadataBase: new URL('https://vidurai.ai'),
  alternates: {
    canonical: '/',
  },
  title: 'Vidurai — Persistent memory for AI coding agents',
  description: 'Local SQLite context, decision tracking, and a 31-tool MCP gateway—so you never re-explain your repo.',
  keywords: ['Vidurai', 'AI coding agents', 'MCP gateway', 'local-first memory', 'SQLite', 'ADR'],
  icons: {
    icon: '/vidurai-mark.svg',
    shortcut: '/favicon.ico',
  },
  openGraph: {
    title: 'Vidurai — Persistent memory for AI coding agents',
    description: 'Local SQLite context, decision tracking, and a 31-tool MCP gateway—so you never re-explain your repo.',
    type: 'website',
    url: 'https://vidurai.ai',
    siteName: 'Vidurai',
    images: [{ url: '/logo.jpg', width: 1200, height: 630, alt: 'Vidurai' }],
  },
  twitter: {
    card: 'summary_large_image',
    title: 'Vidurai — Persistent memory for AI coding agents',
    description: 'Local SQLite context, decision tracking, and a 31-tool MCP gateway.',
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
