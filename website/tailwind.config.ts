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
        'v-bg': '#0B0D19',
        'v-section': '#101525',
        'v-surface': '#151A2B',
        'v-card': '#1D2336',
        'v-primary': '#7C3AED',
        'v-primary-hover': '#6D28D9',
        'v-accent': '#A78BFA',
        'v-text': '#F1F5F9',
        'v-text-secondary': '#B8C0D4',
        'v-text-muted': '#8892A8',
        'v-border': '#30364B',
        'v-success': '#34D399',
        'v-warning': '#FBBF24',
        'v-error': '#F87171',
      },
      fontFamily: {
        sans: ['var(--font-geist-sans)', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['var(--font-geist-mono)', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
      maxWidth: {
        site: '1200px',
      },
    },
  },
  plugins: [],
}

export default config
