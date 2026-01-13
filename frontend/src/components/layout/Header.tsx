import { Link } from 'react-router-dom'
import { motion } from 'framer-motion'
import {
  Menu,
  Globe,
  Bell,
  Settings,
  Activity,
} from 'lucide-react'
import { useAppStore, useLanguage, useSetLanguage } from '@/store/useAppStore'
import { getTranslation, type Language } from '@/i18n'
import { Button } from '@/components/ui'

export function Header() {
  const toggleSidebar = useAppStore((state) => state.toggleSidebar)
  const language = useLanguage()
  const setLanguage = useSetLanguage()
  const t = getTranslation(language)

  const toggleLanguage = () => {
    const newLang: Language = language === 'de' ? 'en' : 'de'
    setLanguage(newLang)
  }

  return (
    <header className="sticky top-0 z-40 flex h-16 items-center gap-4 border-b border-dark-700 bg-dark-900/95 backdrop-blur-sm px-4 md:px-6">
      {/* Mobile menu button */}
      <Button
        variant="ghost"
        size="sm"
        className="md:hidden"
        onClick={toggleSidebar}
        aria-label="Toggle menu"
      >
        <Menu className="h-5 w-5" />
      </Button>

      {/* Logo */}
      <Link to="/" className="flex items-center gap-2">
        <motion.div
          whileHover={{ rotate: 360 }}
          transition={{ duration: 0.5 }}
          className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary-600"
        >
          <Activity className="h-5 w-5 text-white" />
        </motion.div>
        <span className="hidden font-semibold text-dark-100 md:inline-block">
          {t.common.appName}
        </span>
      </Link>

      {/* Spacer */}
      <div className="flex-1" />

      {/* Actions */}
      <div className="flex items-center gap-2">
        {/* Language toggle */}
        <Button
          variant="ghost"
          size="sm"
          onClick={toggleLanguage}
          className="flex items-center gap-2"
          aria-label="Toggle language"
        >
          <Globe className="h-4 w-4" />
          <span className="text-xs uppercase">{language}</span>
        </Button>

        {/* Notifications */}
        <Button
          variant="ghost"
          size="sm"
          aria-label="Notifications"
          className="relative"
        >
          <Bell className="h-5 w-5" />
          <span className="absolute -top-0.5 -right-0.5 h-2 w-2 rounded-full bg-accent-red" />
        </Button>

        {/* Settings */}
        <Link to="/settings">
          <Button variant="ghost" size="sm" aria-label="Settings">
            <Settings className="h-5 w-5" />
          </Button>
        </Link>
      </div>
    </header>
  )
}
