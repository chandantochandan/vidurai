import { ReactNode } from 'react'

interface ChangelogItemProps {
  version: string
  title: string
  date?: string
  latest?: boolean
  children: ReactNode
}

export default function ChangelogItem({ version, title, date, latest = false, children }: ChangelogItemProps) {
  return (
    <article className="rounded-2xl border border-v-border bg-v-surface p-6 sm:p-7 mb-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 pb-4 mb-4 border-b border-v-border/70">
        <div className="flex items-center gap-3">
          <span
            className={`px-2.5 py-1 rounded-md text-xs font-mono font-semibold border ${
              latest
                ? 'bg-v-primary/15 text-v-accent border-v-primary/40'
                : 'bg-v-card text-v-text-secondary border-v-border'
            }`}
          >
            {version}
          </span>
          <h2 className="text-[20px] sm:text-[22px] font-semibold text-v-text">
            {title}
          </h2>
        </div>
        {date && <span className="text-xs font-mono text-v-text-muted">{date}</span>}
      </div>
      <div className="text-[15px] sm:text-[16px] text-v-text-secondary leading-relaxed space-y-2">
        {children}
      </div>
    </article>
  )
}
