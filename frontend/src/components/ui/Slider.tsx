import { cn } from '@/lib/utils'

interface SliderProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label?: string
  showValue?: boolean
  valueFormatter?: (value: number) => string
}

export function Slider({
  label,
  showValue = true,
  valueFormatter,
  className,
  value,
  min = 0,
  max = 100,
  ...props
}: SliderProps) {
  const numValue = Number(value) || 0
  const percentage = ((numValue - Number(min)) / (Number(max) - Number(min))) * 100

  const displayValue = valueFormatter
    ? valueFormatter(numValue)
    : numValue.toString()

  return (
    <div className={cn('space-y-2', className)}>
      {(label || showValue) && (
        <div className="flex justify-between text-sm">
          {label && <span className="text-dark-200">{label}</span>}
          {showValue && <span className="text-dark-400">{displayValue}</span>}
        </div>
      )}
      <div className="relative">
        <input
          type="range"
          value={value}
          min={min}
          max={max}
          className={cn(
            'w-full h-2 rounded-full appearance-none cursor-pointer',
            'bg-dark-700',
            '[&::-webkit-slider-thumb]:appearance-none',
            '[&::-webkit-slider-thumb]:w-4',
            '[&::-webkit-slider-thumb]:h-4',
            '[&::-webkit-slider-thumb]:rounded-full',
            '[&::-webkit-slider-thumb]:bg-primary-500',
            '[&::-webkit-slider-thumb]:cursor-pointer',
            '[&::-webkit-slider-thumb]:shadow-md',
            '[&::-webkit-slider-thumb]:transition-transform',
            '[&::-webkit-slider-thumb]:hover:scale-110',
            '[&::-moz-range-thumb]:w-4',
            '[&::-moz-range-thumb]:h-4',
            '[&::-moz-range-thumb]:rounded-full',
            '[&::-moz-range-thumb]:bg-primary-500',
            '[&::-moz-range-thumb]:border-0',
            '[&::-moz-range-thumb]:cursor-pointer'
          )}
          style={{
            background: `linear-gradient(to right, rgb(59, 130, 246) 0%, rgb(59, 130, 246) ${percentage}%, rgb(64, 65, 79) ${percentage}%, rgb(64, 65, 79) 100%)`,
          }}
          {...props}
        />
      </div>
    </div>
  )
}
