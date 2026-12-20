import { EmptyState } from '@/components/EmptyState'
import { PageHeader } from '@/components/PageHeader'
import './PlaceholderPage.css'

type PlaceholderPageProps = {
  title: string
  description?: string
}

/** Non-business shell page until feature modules are implemented. */
export function PlaceholderPage({
  title,
  description = 'This section is not implemented yet.',
}: PlaceholderPageProps) {
  return (
    <section className="placeholder-page surface">
      <PageHeader title={title} />
      <EmptyState description={description} />
    </section>
  )
}
