import { useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth/useAuth'
import { roleHome } from '../auth/roles'
import { AuthLayout } from '../components/layout/AuthLayout'
import { EasyboxLogo } from '../components/brand/EasyboxLogo'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { isVendorHostname, useVendorBranding } from '../lib/tenant'

export function LoginPage() {
  const { user, login } = useAuth()
  const branding = useVendorBranding()
  const vendorHost = isVendorHostname()
  const navigate = useNavigate()
  const [credentialType, setCredentialType] = useState<'email' | 'phone'>('email')
  const [identifier, setIdentifier] = useState('')
  const [password, setPassword] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)

  if (user) return <Navigate to={roleHome[user.role]} replace />

  async function submit(event: FormEvent) {
    event.preventDefault(); setError(null); setSubmitting(true)
    try {
      const result = await login(credentialType === 'email'
        ? { method: 'email', email: identifier, password }
        : { method: 'phone', phone_number: identifier, password })
      if (result.kind === 'otp_required') navigate('/verify-otp', { replace: true })
      else navigate(roleHome[result.user.role], { replace: true })
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : 'Unable to sign in.')
    } finally { setSubmitting(false) }
  }

  if (vendorHost && branding.isLoading) return <main className="grid min-h-screen place-items-center bg-[#F7F7F8]" role="status">Loading vendor login…</main>
  if (vendorHost && (branding.isError || !branding.data)) return <main className="grid min-h-screen place-items-center bg-[#F7F7F8] p-5"><Card className="max-w-md p-8 text-center"><EasyboxLogo className="justify-center" /><h1 className="mt-7 text-xl font-black text-[#21133D]">Vendor portal unavailable</h1><p className="mt-2 text-sm leading-6 text-slate-600">This hostname is not registered with Easybox. Contact Easybox support if you believe this is an error.</p></Card></main>

  const vendor = branding.data
  const tenantInactive = vendorHost && vendor?.status !== 'ACTIVE'
  const portalDisabled = vendorHost && vendor?.vendor_portal_enabled === false
  const image = vendorHost ? '/brand/easybox-vendor.jpg' : '/brand/easybox-rider.png'

  return <AuthLayout image={image} eyebrow={vendor ? 'Vendor operations portal' : 'Easybox Logistics platform'} title={vendor ? `Move ${vendor.business_name} orders with clarity.` : 'Keep every delivery moving.'} description={vendor ? 'A focused workspace for your team to manage orders, riders and fulfilment.' : 'One connected command centre for vendors, dispatchers and last-mile operations.'} vendor={vendor && <span className="mt-6 inline-flex items-center gap-3 rounded-2xl border border-white/15 bg-white/10 px-4 py-3 text-sm text-white backdrop-blur"><span className="h-2 w-2 rounded-full bg-[#FF4AAE]" />{vendor.business_name} vendor workspace</span>}>
    <Card className="overflow-hidden p-6 sm:p-8">
      <div className="mb-8 flex items-center justify-between"><div><p className="text-xs font-black uppercase tracking-[0.2em] text-[#EC008C]">Welcome back</p><h1 className="mt-2 text-3xl font-black tracking-tight text-[#21133D]">Sign in{vendor ? ` to ${vendor.business_name}` : ' to Easybox'}</h1><p className="mt-2 text-sm leading-6 text-slate-500">Use your account credentials to continue.</p></div><div className="hidden sm:block"><EasyboxLogo compact /></div></div>
      {vendor && <div className="mb-5 flex items-center justify-between rounded-xl bg-pink-50 px-4 py-3 text-xs"><span className="font-bold text-[#21133D]">{vendor.business_name} portal</span><span className={`rounded-full px-2.5 py-1 font-black ${vendor.status === 'ACTIVE' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>{vendor.status}</span></div>}
      <div className="grid grid-cols-2 rounded-xl bg-slate-100 p-1" role="tablist" aria-label="Login method"><button type="button" role="tab" aria-selected={credentialType === 'email'} onClick={() => { setCredentialType('email'); setIdentifier(''); setError(null) }} className={`h-11 rounded-lg text-sm font-bold transition ${credentialType === 'email' ? 'bg-white text-[#21133D] shadow-sm' : 'text-slate-500'}`}>Email</button><button type="button" role="tab" aria-selected={credentialType === 'phone'} onClick={() => { setCredentialType('phone'); setIdentifier(''); setError(null) }} className={`h-11 rounded-lg text-sm font-bold transition ${credentialType === 'phone' ? 'bg-white text-[#21133D] shadow-sm' : 'text-slate-500'}`}>Phone</button></div>
      {tenantInactive && <div role="alert" className="mt-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">This vendor account is not active. Please contact Easybox support.</div>}
      {portalDisabled && <div role="alert" className="mt-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">This vendor portal is disabled. Please contact Easybox support.</div>}
      {error && <div role="alert" className="mt-5 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {!portalDisabled && <form onSubmit={submit} className="mt-6 space-y-5"><label className="block text-sm font-bold text-[#21133D]">{credentialType === 'email' ? 'Email address' : 'Phone number'}<input aria-label={credentialType === 'email' ? 'Email address' : 'Phone number'} type={credentialType === 'email' ? 'email' : 'tel'} value={identifier} onChange={(event) => setIdentifier(event.target.value)} autoComplete={credentialType === 'email' ? 'username' : 'tel'} className="mt-2 h-12 w-full rounded-xl border border-[#E8E5EC] bg-white px-4 text-sm outline-none transition focus:border-[#EC008C] focus:ring-4 focus:ring-pink-100" placeholder={credentialType === 'email' ? 'name@company.com' : '0700000000'} required /></label><label className="block text-sm font-bold text-[#21133D]">Password<input aria-label="Password" type="password" value={password} onChange={(event) => setPassword(event.target.value)} autoComplete="current-password" className="mt-2 h-12 w-full rounded-xl border border-[#E8E5EC] bg-white px-4 text-sm outline-none transition focus:border-[#EC008C] focus:ring-4 focus:ring-pink-100" placeholder="Enter your password" required /></label><Button type="submit" className="h-12 w-full" disabled={submitting || !identifier || !password || Boolean(tenantInactive)}>{submitting ? 'Signing in…' : 'Sign in'}</Button></form>}
      {!portalDisabled && <p className="mt-6 text-center text-xs text-slate-500">Forgot your password? Contact your Easybox administrator.</p>}
    </Card>
  </AuthLayout>
}
