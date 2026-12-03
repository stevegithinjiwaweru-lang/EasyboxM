import type { PropsWithChildren, ReactNode } from 'react'
import { EasyboxLogo } from '../brand/EasyboxLogo'

export function AuthLayout({ children, image, eyebrow, title, description, vendor }: PropsWithChildren<{ image: string; eyebrow: string; title: string; description: string; vendor?: ReactNode }>) {
  return <main className="min-h-screen bg-[#F7F7F8] lg:grid lg:grid-cols-[minmax(0,1.12fr)_minmax(420px,.88fr)]">
    <section className="relative hidden min-h-screen overflow-hidden bg-[#21133D] lg:block">
      <img src={image} alt="Easybox Logistics" className="absolute inset-0 h-full w-full object-cover opacity-80" loading="eager" />
      <div className="absolute inset-0 bg-gradient-to-t from-[#21133D] via-[#21133D]/35 to-[#21133D]/10" />
      <div className="relative flex min-h-screen flex-col justify-between p-10 xl:p-14"><EasyboxLogo inverse /><div className="max-w-xl text-white"><p className="text-xs font-black uppercase tracking-[0.28em] text-[#FF4AAE]">{eyebrow}</p><h1 className="mt-4 text-4xl font-black leading-[1.05] tracking-tight xl:text-6xl">{title}</h1><p className="mt-5 max-w-md text-base leading-7 text-violet-100">{description}</p>{vendor}</div><p className="text-xs text-violet-200/80">Your last mile partner.</p></div>
    </section>
    <section className="flex min-h-screen items-center justify-center px-4 py-8 sm:px-8"><div className="w-full max-w-md"><div className="mb-8 lg:hidden"><EasyboxLogo /></div>{children}</div></section>
  </main>
}
