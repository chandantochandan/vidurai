import { ReactNode } from 'react'

interface StepCardProps {
  number: string
  title: string
  children: ReactNode
}

export default function StepCard({ number, title, children }: StepCardProps) {
  return (
    <div className="v-card-hover rounded-xl p-6 flex flex-col h-full">
      <div className="flex items-center gap-3 mb-4">
        <span className="inline-flex items-center justify-center w-7 h-7 rounded-full bg-[#7C6BFF]/15 border border-[#7C6BFF]/35 text-[#A78BFA] text-xs font-mono font-semibold flex-shrink-0">
          {number}
        </span>
        <h3 className="text-base sm:text-lg font-semibold text-vidurai-text leading-snug">
          {title}
        </h3>
      </div>
      <div className="text-sm text-vidurai-muted leading-relaxed">
        {children}
      </div>
    </div>
  )
}
