import { Card } from '../ui/Card'
import { Button } from '../ui/Button'

export function ShellPlaceholder({ title }: { title: string }) {
  return (
    <div className="mx-auto max-w-6xl">
      <div className="mb-6 flex items-end justify-between gap-4">
        <div>
          <p className="mb-1 text-sm font-semibold text-[#EC008C]">Easybox foundation</p>
          <h1 className="text-2xl font-bold tracking-tight text-[#111111] sm:text-3xl">{title}</h1>
        </div>
        <Button variant="secondary">Workspace setup</Button>
      </div>
      <Card className="min-h-96 p-6 sm:p-8">
        <div className="max-w-xl">
          <h2 className="text-lg font-semibold text-[#111111]">Application shell ready</h2>
          <p className="mt-2 leading-6 text-gray-600">
            Routing, server-state infrastructure, API configuration, layout primitives, and the Easybox design system are established. Management workflows will be added in later milestones.
          </p>
        </div>
      </Card>
    </div>
  )
}
