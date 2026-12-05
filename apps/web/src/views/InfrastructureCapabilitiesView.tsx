import { CapabilityCard } from '../components/infrastructure/CapabilityCard'
import { ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import { ENGINEERING_DOMAINS } from '../infrastructure/engineeringCapabilities'
import type { OpenView } from '../types'

/**
 * Six Core Engineering Capabilities landing page.
 * Fixed 3x2 domain grid; counts are derived from primary capabilities.
 */
export function InfrastructureCapabilitiesView({
  openView,
}: {
  openView: OpenView
}) {
  const { t } = useI18n()

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('engcap.ui.eyebrow')}
          title={t('engcap.ui.title')}
          description={t('engcap.ui.description')}
        />

        <section className="engcap-domain-grid" aria-label={t('engcap.ui.title')}>
          {ENGINEERING_DOMAINS.map((domain) => (
            <CapabilityCard
              domain={domain}
              key={domain.id}
              onOpen={() =>
                openView(
                  'infrastructure-domain',
                  { id: domain.id },
                  t(domain.nameEnKey),
                )
              }
            />
          ))}
        </section>

        <p className="registry-footnote">{t('engcap.ui.baselineNote')}</p>
      </div>
    </div>
  )
}
