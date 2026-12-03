import { useLocation } from 'react-router-dom'
import { Bell, Settings, UserRound } from 'lucide-react'
import { Card } from '../components/ui/Card'

const screens: Record<string, { title: string; description: string }> = {
  notifications: {
    title: 'Notifications',
    description: 'The current backend does not provide a notifications feed or unread counts. No sample notifications are displayed.',
  },
  settings: {
    title: 'Settings',
    description: 'Vendor-specific settings are not exposed by the current backend. Contact Easybox support for account-level changes.',
  },
  profile: {
    title: 'Profile',
    description: 'Your authenticated profile details are shown below. Contact your Vendor Admin to update team account details.',
  },
}

export default function PortalNotice() {
  const location = useLocation()
  const key = location.pathname.endsWith('notifications') ? 'notifications'
    : location.pathname.endsWith('settings') ? 'settings' : 'profile'
  const screen = screens[key]
  const Icon = key === 'notifications' ? Bell : key === 'settings' ? Settings : UserRound
  return <div className="mx-auto max-w-3xl space-y-6"><div><p className="text-sm font-semibold text-violet-700">Account</p><h1 className="mt-1 text-2xl font-bold text-[#21133D]">{screen.title}</h1></div><Card className="p-6"><div className="flex items-start gap-4"><span className="grid h-11 w-11 place-items-center rounded-xl bg-violet-50 text-violet-700"><Icon className="h-5 w-5" /></span><div><h2 className="font-bold text-slate-900">{screen.title}</h2><p className="mt-2 text-sm leading-6 text-slate-600">{screen.description}</p></div></div></Card></div>
}
