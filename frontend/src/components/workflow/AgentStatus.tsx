import { motion } from 'framer-motion'
import {
  Brain,
  Search,
  BarChart3,
  Pen,
  FileEdit,
} from 'lucide-react'
import { useLanguage } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { cn } from '@/lib/utils'
import type { AgentRole } from '@/api/types'

interface AgentStatusProps {
  activeAgent?: string
  className?: string
}

interface Agent {
  role: AgentRole
  icon: React.ReactNode
  color: string
}

export function AgentStatus({ activeAgent, className }: AgentStatusProps) {
  const language = useLanguage()
  const t = getTranslation(language)

  const agents: Agent[] = [
    {
      role: 'coordinator',
      icon: <Brain className="h-5 w-5" />,
      color: 'text-primary-400 bg-primary-500/20',
    },
    {
      role: 'researcher',
      icon: <Search className="h-5 w-5" />,
      color: 'text-accent-green bg-accent-green/20',
    },
    {
      role: 'analyst',
      icon: <BarChart3 className="h-5 w-5" />,
      color: 'text-accent-yellow bg-accent-yellow/20',
    },
    {
      role: 'writer',
      icon: <Pen className="h-5 w-5" />,
      color: 'text-accent-purple bg-accent-purple/20',
    },
    {
      role: 'editor',
      icon: <FileEdit className="h-5 w-5" />,
      color: 'text-pink-400 bg-pink-500/20',
    },
  ]

  return (
    <div className={cn('space-y-3', className)}>
      <h4 className="text-sm font-medium text-dark-300">
        {language === 'de' ? 'Agenten' : 'Agents'}
      </h4>
      <div className="flex flex-wrap gap-2">
        {agents.map((agent) => {
          const isActive = activeAgent?.toLowerCase() === agent.role
          const label = t.agents[agent.role]

          return (
            <motion.div
              key={agent.role}
              animate={isActive ? { scale: [1, 1.05, 1] } : {}}
              transition={{ repeat: isActive ? Infinity : 0, duration: 2 }}
              className={cn(
                'flex items-center gap-2 rounded-lg px-3 py-2 text-sm transition-all',
                isActive
                  ? cn(agent.color, 'ring-2 ring-white/20')
                  : 'bg-dark-800 text-dark-500'
              )}
            >
              <span className={isActive ? '' : 'opacity-50'}>{agent.icon}</span>
              <span className="hidden sm:inline">{label}</span>
              {isActive && (
                <span className="relative flex h-2 w-2">
                  <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-current opacity-75" />
                  <span className="relative inline-flex rounded-full h-2 w-2 bg-current" />
                </span>
              )}
            </motion.div>
          )
        })}
      </div>
    </div>
  )
}
