import { cn } from '@/lib/utils'

type BadgeVariant = 'default' | 'success' | 'warning' | 'error' | 'info'

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant
}

const variants: Record<BadgeVariant, string> = {
  default: 'bg-dark-700 text-dark-200',
  success: 'bg-accent-green/20 text-accent-green',
  warning: 'bg-accent-yellow/20 text-accent-yellow',
  error: 'bg-accent-red/20 text-accent-red',
  info: 'bg-primary-500/20 text-primary-400',
}

export function Badge({ className, variant = 'default', children, ...props }: BadgeProps) {
  return (
    <span
      className={cn(
        'inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium',
        variants[variant],
        className
      )}
      {...props}
    >
      {children}
    </span>
  )
}

// Status-specific badge
interface StatusBadgeProps {
  status: string
  className?: string
}

export function StatusBadge({ status, className }: StatusBadgeProps) {
  const getVariant = (): BadgeVariant => {
    switch (status) {
      case 'completed':
        return 'success'
      case 'failed':
      case 'cancelled':
        return 'error'
      case 'pending':
        return 'default'
      case 'researching':
      case 'analyzing':
      case 'writing':
      case 'editing':
      case 'generating_pdf':
        return 'info'
      case 'initializing':
      case 'iterating':
      case 'quality_check':
        return 'warning'
      default:
        return 'default'
    }
  }

  return (
    <Badge variant={getVariant()} className={className}>
      {status.replace(/_/g, ' ')}
    </Badge>
  )
}
