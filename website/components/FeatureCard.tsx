import { ReactNode } from 'react'

interface FeatureCardProps {
  title: string
  children: ReactNode
  icon?: ReactNode
}

export default function FeatureCard({ title, children, icon }: FeatureCardProps) {
  return (
    <div className="v-card-hover rounded-xl p-6 flex flex-col h-full">
      {icon && (
        <div className="w-9 h-9 rounded-lg bg-[#7C6BFF]/10 border border-[#7C6BFF]/25 flex items-center justify-center text-[#A78BFA] mb-4 flex-shrink-0">
          {icon}
        </div>
      )}
      <h3 className="text-base font-semibold text-vidurai-text leading-snug mb-2">
        {title}
      </h3>
      <p className="text-sm text-vidurai-muted leading-relaxed">
        {children}
      </p>
    </div>
  )
}
