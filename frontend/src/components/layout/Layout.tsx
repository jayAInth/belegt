import { Outlet } from 'react-router-dom'
import { motion } from 'framer-motion'
import { Header } from './Header'
import { Sidebar } from './Sidebar'
import { ToastContainer } from '@/components/ui'
import { useSidebarOpen } from '@/store/useAppStore'
import { cn } from '@/lib/utils'

export function Layout() {
  const sidebarOpen = useSidebarOpen()

  return (
    <div className="min-h-screen bg-dark-900">
      <Header />
      <div className="flex">
        <Sidebar />
        <motion.main
          className={cn(
            'flex-1 min-h-[calc(100vh-4rem)] transition-all duration-300',
            sidebarOpen ? 'md:ml-0' : 'md:ml-0'
          )}
        >
          <div className="container mx-auto p-4 md:p-6 lg:p-8">
            <Outlet />
          </div>
        </motion.main>
      </div>
      <ToastContainer />
    </div>
  )
}
