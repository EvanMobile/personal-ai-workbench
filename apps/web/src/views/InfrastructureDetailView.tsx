import { Icon } from '../components/Icon'
import { RegistryStatusBadge } from '../components/infrastructure/RegistryStatusBadge'
import { EmptyState, MicroLabel, ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import {
  ECOSYSTEM_GROUPS,
  getEcosystemEntry,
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
  const entry = getEcosystemEntry(infrastructureId)
  const backToEcosystem = () =>
    openView(
      'infrastructure-ecosystem',
      undefined,
      t('nav.ecosystemInfrastructure'),
    )

  if (!detail) {
    return (
      <div className="view-scroll">
        <div className="view-inner registry-page">
          <ViewHeader
            eyebrow={t('infrastructure.ecosystem.eyebrow')}
            title={t('infrastructure.registry.unknownTitle')}
            description={t('infrastructure.registry.unknownBody')}
            back={{
              label: t('infrastructure.ecosystem.back'),
              onClick: backToEcosystem,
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
                onClick={backToEcosystem}
              >
                {t('infrastructure.registry.unknownAction')}
              </button>
            }
          />
        </div>
      </div>
    )
  }

  const group = ECOSYSTEM_GROUPS.find((item) => item.id === entry?.group)
  const showsCapabilityGrid = entry?.group === 'third-party'

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('infrastructure.ecosystem.eyebrow')}
          title={t(detail.titleKey)}
          description={t(detail.summaryKey)}
          back={{
            label: t('infrastructure.ecosystem.back'),
            onClick: backToEcosystem,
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

        {group && (
          <section className="registry-section">
            <div className="section-head">
              <MicroLabel>
                {t('infrastructure.ecosystem.groupLabel')}
              </MicroLabel>
            </div>
            <p className="registry-section-description">{t(group.titleKey)}</p>
            <p className="registry-section-description">
              {t(group.descriptionKey)}
            </p>
          </section>
        )}

        {detail.noteKeys.length > 0 && (
          <section className="registry-section registry-detail-notes">
            <div className="section-head">
              <MicroLabel>{t('infrastructure.registry.notes')}</MicroLabel>
              <span className="section-index">01</span>
            </div>
            <ul>
              {detail.noteKeys.map((key) => (
                <li key={key}>{t(key)}</li>
              ))}
            </ul>
          </section>
        )}

        {showsCapabilityGrid && (
          <p className="registry-footnote">
            {t('infrastructure.detail.capabilityGridPending')}
          </p>
        )}
      </div>
    </div>
  )
}
