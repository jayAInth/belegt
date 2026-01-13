import { NavLink, useLocation } from 'react-router-dom'
import { motion, AnimatePresence } from 'framer-motion'
import {
  LayoutDashboard,
  Plus,
  ListTodo,
  Settings,
  ChevronLeft,
  Activity,
} from 'lucide-react'
import { useAppStore, useLanguage, useSidebarOpen } from '@/store/useAppStore'
import { getTranslation } from '@/i18n'
import { cn } from '@/lib/utils'

interface NavItemProps {
  to: string
  icon: React.ReactNode
  label: string
  collapsed: boolean
}

function NavItem({ to, icon, label, collapsed }: NavItemProps) {
  const location = useLocation()
  const isActive = location.pathname === to

  return (
    <NavLink to={to}>
      <motion.div
        whileHover={{ x: 4 }}
        whileTap={{ scale: 0.98 }}
        className={cn(
          'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors',
          isActive
            ? 'bg-primary-600/20 text-primary-400'
            : 'text-dark-400 hover:bg-dark-800 hover:text-dark-100'
        )}
      >
        <span className="flex-shrink-0">{icon}</span>
        <AnimatePresence mode="wait">
          {!collapsed && (
            <motion.span
              initial={{ opacity: 0, width: 0 }}
              animate={{ opacity: 1, width: 'auto' }}
              exit={{ opacity: 0, width: 0 }}
              className="whitespace-nowrap overflow-hidden"
            >
              {label}
            </motion.span>
          )}
        </AnimatePresence>
      </motion.div>
    </NavLink>
  )
}

export function Sidebar() {
  const sidebarOpen = useSidebarOpen()
  const toggleSidebar = useAppStore((state) => state.toggleSidebar)
  const language = useLanguage()
  const t = getTranslation(language)

  const navItems = [
    { to: '/', icon: <LayoutDashboard className="h-5 w-5" />, label: t.nav.dashboard },
    { to: '/workflows/new', icon: <Plus className="h-5 w-5" />, label: t.nav.newWorkflow },
    { to: '/workflows', icon: <ListTodo className="h-5 w-5" />, label: t.nav.workflows },
    { to: '/settings', icon: <Settings className="h-5 w-5" />, label: t.nav.settings },
  ]

  return (
    <>
      {/* Mobile overlay */}
      <AnimatePresence>
        {sidebarOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            onClick={toggleSidebar}
            className="fixed inset-0 z-30 bg-black/50 md:hidden"
          />
        )}
      </AnimatePresence>

      {/* Sidebar */}
      <motion.aside
        initial={false}
        animate={{
          width: sidebarOpen ? 240 : 72,
          x: 0,
        }}
        className={cn(
          'fixed left-0 top-16 bottom-0 z-40 flex flex-col border-r border-dark-700 bg-dark-900',
          'md:relative md:top-0',
          !sidebarOpen && '-translate-x-full md:translate-x-0'
        )}
      >
        {/* Navigation */}
        <nav className="flex-1 space-y-1 p-3">
          {navItems.map((item) => (
            <NavItem
              key={item.to}
              to={item.to}
              icon={item.icon}
              label={item.label}
              collapsed={!sidebarOpen}
            />
          ))}
        </nav>

        {/* Collapse button */}
        <div className="hidden md:block border-t border-dark-700 p-3">
          <button
            onClick={toggleSidebar}
            className="flex w-full items-center justify-center rounded-lg p-2 text-dark-400 hover:bg-dark-800 hover:text-dark-100 transition-colors"
          >
            <motion.div
              animate={{ rotate: sidebarOpen ? 0 : 180 }}
              transition={{ duration: 0.2 }}
            >
              <ChevronLeft className="h-5 w-5" />
            </motion.div>
          </button>
        </div>

        {/* Footer */}
        <div className="border-t border-dark-700 p-3">
          <div className={cn(
            'flex items-center gap-3 rounded-lg bg-dark-800/50 p-3',
            !sidebarOpen && 'justify-center'
          )}>
            <div className="flex h-8 w-8 items-center justify-center rounded-full bg-primary-600/20">
              <Activity className="h-4 w-4 text-primary-400" />
            </div>
            <AnimatePresence mode="wait">
              {sidebarOpen && (
                <motion.div
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  exit={{ opacity: 0 }}
                  className="flex-1 min-w-0"
                >
                  <p className="text-xs font-medium text-dark-200 truncate">v1.0.0</p>
                  <p className="text-xs text-dark-500 truncate">B2B Research</p>
                </motion.div>
              )}
            </AnimatePresence>
          </div>
        </div>
      </motion.aside>
    </>
  )
}
