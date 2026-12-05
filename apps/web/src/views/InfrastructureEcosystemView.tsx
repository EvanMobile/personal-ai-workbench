import { Icon } from '../components/Icon'
import { RegistryStatusBadge } from '../components/infrastructure/RegistryStatusBadge'
import { MicroLabel, ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import {
  ECOSYSTEM_ENTRIES,
  ECOSYSTEM_GROUPS,
  EXCLUDED_INFRASTRUCTURE,
  type EcosystemEntry,
} from '../infrastructure/registry'
import type { OpenView } from '../types'
import { cx } from '../utils'

export function InfrastructureEcosystemView({
  openView,
}: {
  openView: OpenView
}) {
  const { t } = useI18n()

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('infrastructure.ecosystem.eyebrow')}
          title={t('infrastructure.ecosystem.title')}
          description={t('infrastructure.ecosystem.description')}
        />

        {ECOSYSTEM_GROUPS.map((group) => {
          const entries = ECOSYSTEM_ENTRIES.filter(
            (entry) => entry.group === group.id,
          )
          return (
            <section className="registry-section" key={group.id}>
              <div className="section-head">
                <MicroLabel className="ecosystem-group-label">
                  {t(group.titleKey)}
                </MicroLabel>
                <span className="section-index">{entries.length}</span>
              </div>
              <p className="registry-section-description">
                {t(group.descriptionKey)}
              </p>
              <div className="registry-ecosystem-grid">
                {entries.map((entry) => (
                  <EcosystemCard
                    entry={entry}
                    key={entry.id}
                    openView={openView}
                  />
                ))}
              </div>
            </section>
          )
        })}

        {EXCLUDED_INFRASTRUCTURE.length > 0 && (
          <p className="registry-excluded-note">
            {t('infrastructure.registry.langSmithNote')}
          </p>
        )}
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
    <article
      className={cx(
        'registry-ecosystem-card',
        `registry-accent-${entry.accent}`,
      )}
    >
      <div className="registry-ecosystem-topline">
        <span className="registry-ecosystem-icon">
          <Icon name={entry.icon} size={24} strokeWidth={1.65} />
        </span>
        <RegistryStatusBadge status={entry.status} />
      </div>
      <div className="registry-ecosystem-head">
        <div>
          <h3>{t(entry.titleKey)}</h3>
          <p>{t(entry.kindKey)}</p>
        </div>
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
