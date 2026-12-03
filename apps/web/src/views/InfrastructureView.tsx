import { Icon } from '../components/Icon'
import { CapabilityCard } from '../components/infrastructure/CapabilityCard'
import { RegistryStatusBadge } from '../components/infrastructure/RegistryStatusBadge'
import { MicroLabel, ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import {
  CAPABILITY_DOMAINS,
  ECOSYSTEM_ENTRIES,
  EXCLUDED_INFRASTRUCTURE,
  REGISTRY_STATUSES,
  type EcosystemEntry,
} from '../infrastructure/registry'
import type { OpenView } from '../types'

export function InfrastructureView({ openView }: { openView: OpenView }) {
  const { t } = useI18n()

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('infrastructure.registry.eyebrow')}
          title={t('infrastructure.registry.title')}
          description={t('infrastructure.registry.description')}
        />

        <section
          className="registry-status-legend"
          aria-label={t('infrastructure.registry.statusLegend')}
        >
          <MicroLabel>{t('infrastructure.registry.statusLegend')}</MicroLabel>
          {REGISTRY_STATUSES.map((status) => (
            <RegistryStatusBadge status={status} key={status} />
          ))}
        </section>

        <section className="registry-section">
          <div className="section-head">
            <MicroLabel>{t('infrastructure.registry.coreTitle')}</MicroLabel>
            <span className="section-index">01</span>
          </div>
          <p className="registry-section-description">
            {t('infrastructure.registry.coreDescription')}
          </p>
          <div className="registry-domain-grid">
            {CAPABILITY_DOMAINS.map((domain) => (
              <CapabilityCard domain={domain} key={domain.id} />
            ))}
          </div>
        </section>

        <section className="registry-section">
          <div className="section-head">
            <MicroLabel>{t('infrastructure.registry.ecosystemTitle')}</MicroLabel>
            <span className="section-index">02</span>
          </div>
          <p className="registry-section-description">
            {t('infrastructure.registry.ecosystemDescription')}
          </p>
          <div className="registry-ecosystem-grid">
            {ECOSYSTEM_ENTRIES.map((entry) => (
              <EcosystemCard entry={entry} key={entry.id} openView={openView} />
            ))}
          </div>
          {EXCLUDED_INFRASTRUCTURE.length > 0 && (
            <p className="registry-excluded-note">
              {t('infrastructure.registry.langSmithNote')}
            </p>
          )}
        </section>

        <p className="registry-footnote">
          {t('infrastructure.registry.manualNote')}
        </p>
      </div>
    </div>
  )
}

function EcosystemCard({
  entry,
  openView,
}: {
  entry: EcosystemEntry
  openView: OpenView
}) {
  const { t } = useI18n()

  return (
    <article className="registry-ecosystem-card">
      <div className="registry-ecosystem-head">
        <div>
          <h3>{t(entry.titleKey)}</h3>
          <p>{t(entry.kindKey)}</p>
        </div>
        <RegistryStatusBadge status={entry.status} />
      </div>
      <p className="registry-ecosystem-summary">{t(entry.summaryKey)}</p>
      <div className="registry-ecosystem-actions">
        <button
          type="button"
          className="button small ghost"
          onClick={() =>
            openView(
              'infrastructure-detail',
              { id: entry.id },
              t(entry.titleKey),
            )
          }
        >
          {t('infrastructure.registry.viewDetail')}
          <Icon name="arrow-up-right" size={12} />
        </button>
        <a
          className="registry-doc-link"
          href={entry.docsUrl}
          target="_blank"
          rel="noopener noreferrer"
        >
          {t('infrastructure.registry.docs')}
          <Icon name="arrow-up-right" size={12} />
        </a>
      </div>
    </article>
  )
}
