import { Icon } from '../components/Icon'
import { CapabilityCard } from '../components/infrastructure/CapabilityCard'
import { RegistryStatusBadge } from '../components/infrastructure/RegistryStatusBadge'
import { EmptyState, MicroLabel, ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import {
  CAPABILITY_DOMAINS,
  getRegistryDetail,
} from '../infrastructure/registry'
import type { OpenView } from '../types'

export function InfrastructureDetailView({
  infrastructureId,
  openView,
}: {
  infrastructureId: string
  openView: OpenView
}) {
  const { t } = useI18n()
  const detail = getRegistryDetail(infrastructureId)

  if (!detail) {
    return (
      <div className="view-scroll">
        <div className="view-inner registry-page">
          <ViewHeader
            eyebrow={t('infrastructure.registry.eyebrow')}
            title={t('infrastructure.registry.unknownTitle')}
            description={t('infrastructure.registry.unknownBody')}
            back={{
              label: t('infrastructure.registry.backToOverview'),
              onClick: () => openView('infrastructure'),
            }}
          />
          <EmptyState
            icon="alert"
            title={t('infrastructure.registry.unknownTitle')}
            description={t('infrastructure.registry.unknownBody')}
            action={
              <button
                type="button"
                className="button primary"
                onClick={() => openView('infrastructure')}
              >
                {t('infrastructure.registry.unknownAction')}
              </button>
            }
          />
        </div>
      </div>
    )
  }

  const domainIds = detail.domainIds ?? []
  const domains = CAPABILITY_DOMAINS.filter((domain) =>
    domainIds.includes(domain.id),
  )

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('infrastructure.registry.eyebrow')}
          title={t(detail.titleKey)}
          description={t(detail.summaryKey)}
          back={{
            label: t('infrastructure.registry.backToOverview'),
            onClick: () => openView('infrastructure'),
          }}
          actions={
            <div className="registry-detail-actions">
              <RegistryStatusBadge status={detail.status} />
              <a
                className="registry-doc-link"
                href={detail.docsUrl}
                target="_blank"
                rel="noopener noreferrer"
              >
                {t('infrastructure.registry.docs')}
                <Icon name="arrow-up-right" size={12} />
              </a>
              {detail.localUrl && (
                <a
                  className="registry-doc-link"
                  href={detail.localUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                >
                  {t('infrastructure.registry.openLocal')}
                  <Icon name="arrow-up-right" size={12} />
                </a>
              )}
            </div>
          }
        />

        {domains.length > 0 && (
          <section className="registry-section">
            <div className="section-head">
              <MicroLabel>{t('infrastructure.registry.capabilities')}</MicroLabel>
              <span className="section-index">01</span>
            </div>
            <div className="registry-domain-grid">
              {domains.map((domain) => (
                <CapabilityCard domain={domain} key={domain.id} />
              ))}
            </div>
          </section>
        )}

        {detail.noteKeys.length > 0 && (
          <section className="registry-section registry-detail-notes">
            <div className="section-head">
              <MicroLabel>{t('infrastructure.registry.notes')}</MicroLabel>
              <span className="section-index">{domains.length > 0 ? '02' : '01'}</span>
            </div>
            <ul>
              {detail.noteKeys.map((key) => (
                <li key={key}>{t(key)}</li>
              ))}
            </ul>
          </section>
        )}
      </div>
    </div>
  )
}
