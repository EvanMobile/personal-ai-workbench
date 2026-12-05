import { Icon } from '../components/Icon'
import { ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import { ENGINEERING_DOMAINS } from '../infrastructure/engineeringCapabilities'
import { ECOSYSTEM_ENTRIES } from '../infrastructure/registry'
import type { OpenView } from '../types'
import { cx } from '../utils'

/**
 * Infrastructure landing page. Commit 1 only provides the module entries and
 * page skeleton; the final animated architecture map belongs to Commit 2.
 */
export function InfrastructureView({ openView }: { openView: OpenView }) {
  const { t } = useI18n()

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('infrastructure.architecture.eyebrow')}
          title={t('infrastructure.architecture.title')}
          description={t('infrastructure.architecture.description')}
        />

        <section className="architecture-overview-grid">
          <button
            type="button"
            className={cx('architecture-overview-card', 'registry-accent-blue')}
            onClick={() =>
              openView(
                'infrastructure-capabilities',
                undefined,
                t('nav.coreCapabilities'),
              )
            }
          >
            <span className="architecture-overview-icon">
              <Icon name="tool" size={26} strokeWidth={1.65} />
            </span>
            <span className="architecture-overview-title">
              {t('infrastructure.architecture.capabilitiesTitle')}
            </span>
            <span className="architecture-overview-body">
              {t('infrastructure.architecture.capabilitiesBody')}
            </span>
            <span className="architecture-overview-meta">
              {t('infrastructure.architecture.capabilitiesMeta', {
                count: ENGINEERING_DOMAINS.length,
              })}
            </span>
            <span className="architecture-overview-action">
              {t('infrastructure.architecture.open')}
              <Icon name="arrow-up-right" size={12} />
            </span>
          </button>

          <button
            type="button"
            className={cx('architecture-overview-card', 'registry-accent-teal')}
            onClick={() =>
              openView(
                'infrastructure-ecosystem',
                undefined,
                t('nav.ecosystemInfrastructure'),
              )
            }
          >
            <span className="architecture-overview-icon">
              <Icon name="layers" size={26} strokeWidth={1.65} />
            </span>
            <span className="architecture-overview-title">
              {t('infrastructure.architecture.ecosystemTitle')}
            </span>
            <span className="architecture-overview-body">
              {t('infrastructure.architecture.ecosystemBody')}
            </span>
            <span className="architecture-overview-meta">
              {t('infrastructure.architecture.ecosystemMeta', {
                count: ECOSYSTEM_ENTRIES.length,
              })}
            </span>
            <span className="architecture-overview-action">
              {t('infrastructure.architecture.open')}
              <Icon name="arrow-up-right" size={12} />
            </span>
          </button>

          <button
            type="button"
            className={cx('architecture-overview-card', 'registry-accent-orange')}
            onClick={() =>
              openView(
                'local-infrastructure',
                undefined,
                t('nav.localInfrastructure'),
              )
            }
          >
            <span className="architecture-overview-icon">
              <Icon name="server" size={26} strokeWidth={1.65} />
            </span>
            <span className="architecture-overview-title">
              {t('infrastructure.architecture.localOpsTitle')}
            </span>
            <span className="architecture-overview-body">
              {t('infrastructure.architecture.localOpsBody')}
            </span>
            <span className="architecture-overview-meta">
              {t('infrastructure.architecture.localOpsMeta')}
            </span>
            <span className="architecture-overview-action">
              {t('infrastructure.architecture.open')}
              <Icon name="arrow-up-right" size={12} />
            </span>
          </button>
        </section>

        <p className="registry-footnote">
          {t('infrastructure.architecture.diagramPending')}
        </p>
      </div>
    </div>
  )
}
