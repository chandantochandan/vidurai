import type { Config } from 'tailwindcss'

const config: Config = {
  content: [
    './pages/**/*.{js,ts,jsx,tsx,mdx}',
    './components/**/*.{js,ts,jsx,tsx,mdx}',
    './app/**/*.{js,ts,jsx,tsx,mdx}',
  ],
  theme: {
    extend: {
      colors: {
        'vidurai-canvas': '#090B11',
        'vidurai-surface': '#111521',
        'vidurai-footer': '#0B0E17',
        'vidurai-purple': '#7C6BFF',
        'vidurai-accent': '#A78BFA',
        'vidurai-text': '#ECEFF4',
        'vidurai-muted': '#94A3B8',
        'bg-deep': '#090B11',
        'bg-soft': '#111521',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Segoe UI', 'Roboto', 'sans-serif'],
        mono: ['ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
    },
  },
  plugins: [],
}

export default config
