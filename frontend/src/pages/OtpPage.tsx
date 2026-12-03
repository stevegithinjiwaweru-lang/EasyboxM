import { useEffect, useState, type FormEvent } from 'react'
import { Navigate, useNavigate } from 'react-router-dom'
import { ShieldCheck } from 'lucide-react'
import { useAuth } from '../auth/useAuth'
import { roleHome } from '../auth/roles'
import { AuthLayout } from '../components/layout/AuthLayout'
import { Button } from '../components/ui/Button'
import { Card } from '../components/ui/Card'
import { useVendorBranding } from '../lib/tenant'

export function OtpPage() {
  const { otpChallenge, verifyOtp, resendOtp, user } = useAuth()
  const { data: vendor } = useVendorBranding()
  const navigate = useNavigate()
  const [otp, setOtp] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [resending, setResending] = useState(false)
  const [resendSeconds, setResendSeconds] = useState(60)
  const [successMessage, setSuccessMessage] = useState<string | null>(null)

  useEffect(() => { if (resendSeconds <= 0) return; const timer = window.setTimeout(() => setResendSeconds((seconds) => seconds - 1), 1000); return () => window.clearTimeout(timer) }, [resendSeconds])
  if (user) return <Navigate to={roleHome[user.role]} replace />
  if (!otpChallenge) return <Navigate to="/login" replace />

  async function submit(event: FormEvent) {
    event.preventDefault(); setError(null); setSuccessMessage(null); setSubmitting(true)
    try { const authenticated = await verifyOtp(otp); navigate(roleHome[authenticated.role], { replace: true }) }
    catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to verify the code.') }
    finally { setSubmitting(false) }
  }
  async function resend() {
    setError(null); setSuccessMessage(null); setResending(true)
    try { const message = await resendOtp(); setResendSeconds(60); setSuccessMessage(message) }
    catch (requestError) { setError(requestError instanceof Error ? requestError.message : 'Unable to resend the code.') }
    finally { setResending(false) }
  }

  return <AuthLayout image="/brand/easybox-rider.png" eyebrow="Secure access" title="A secure step before you enter." description="Protecting every Easybox operation with simple, dependable access." vendor={vendor && <span className="mt-6 inline-flex items-center gap-3 rounded-2xl border border-white/15 bg-white/10 px-4 py-3 text-sm text-white backdrop-blur"><span className="h-2 w-2 rounded-full bg-[#FF4AAE]" />{vendor.business_name}</span>}>
    <Card className="p-6 sm:p-8"><div className="mb-8"><div className="grid h-12 w-12 place-items-center rounded-2xl bg-pink-50 text-[#EC008C]"><ShieldCheck className="h-6 w-6" /></div><p className="mt-6 text-xs font-black uppercase tracking-[0.2em] text-[#EC008C]">{vendor?.business_name ?? 'Easybox'} security check</p><h1 className="mt-2 text-3xl font-black tracking-tight text-[#21133D]">Verify your email</h1><p className="mt-3 text-sm leading-6 text-slate-500">Enter the six-digit code sent to your email. The code expires after five minutes.</p></div>
      <div className="mb-5 flex items-center gap-2 text-xs font-bold text-slate-500"><span className="grid h-6 w-6 place-items-center rounded-full bg-emerald-100 text-emerald-700">✓</span>Credentials accepted <span className="h-px flex-1 bg-slate-200" /><span className="grid h-6 w-6 place-items-center rounded-full bg-[#EC008C] text-white">2</span>Verify identity</div>
      {error && <div role="alert" className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">{error}</div>}
      {successMessage && <div role="status" className="mb-4 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">{successMessage}</div>}
      <form onSubmit={submit} className="space-y-5"><label className="block text-sm font-bold text-[#21133D]">Verification code<input aria-label="Verification code" value={otp} onChange={(event) => setOtp(event.target.value.replace(/[^0-9]/g, '').slice(0, 6))} inputMode="numeric" autoComplete="one-time-code" maxLength={6} className="mt-2 h-14 w-full rounded-xl border border-[#E8E5EC] px-4 text-center text-2xl font-black tracking-[0.55em] outline-none transition focus:border-[#EC008C] focus:ring-4 focus:ring-pink-100" placeholder="000000" required /></label><Button type="submit" className="h-12 w-full" disabled={submitting || otp.length !== 6}>{submitting ? 'Verifying…' : 'Verify and continue'}</Button></form>
      <button type="button" onClick={resend} disabled={resending || resendSeconds > 0} className="mt-6 w-full text-sm font-bold text-[#C80078] transition hover:text-[#EC008C] disabled:text-slate-400">{resendSeconds > 0 ? `Resend available in ${resendSeconds}s` : resending ? 'Sending…' : 'Resend verification code'}</button>
    </Card>
  </AuthLayout>
}
