import { useI18n } from '../../i18n'
import {
  summarizeDomain,
  type EngineeringDomain,
} from '../../infrastructure/engineeringCapabilities'
import { cx } from '../../utils'
import { Icon } from '../Icon'

/**
 * One cell of the 3x2 Core Engineering Capabilities grid.
 *
 * The card carries no hand-maintained domain status: the three counts are
 * derived from the domain's primary capabilities on every render.
 */
export function CapabilityCard({
  domain,
  onOpen,
}: {
  domain: EngineeringDomain
  onOpen: () => void
}) {
  const { t } = useI18n()
  const summary = summarizeDomain(domain)

  return (
    <button
      type="button"
      className={cx(
        'engcap-domain-card',
        `registry-accent-${domain.accent}`,
      )}
      onClick={onOpen}
      aria-label={`${t(domain.nameEnKey)} — ${t(domain.nameZhKey)}`}
    >
      <span className="engcap-domain-topline">
        <span className="engcap-domain-icon">
          <Icon name={domain.icon} size={26} strokeWidth={1.65} />
        </span>
        <span className="engcap-domain-count">
          {t('engcap.ui.domainCount', {
            count: domain.primaryCapabilities.length,
          })}
        </span>
      </span>

      <span className="engcap-domain-titles">
        <span className="engcap-domain-name-en">{t(domain.nameEnKey)}</span>
        <span className="engcap-domain-name-zh">{t(domain.nameZhKey)}</span>
      </span>

      <span className="engcap-domain-summary">{t(domain.summaryKey)}</span>

      <span className="engcap-domain-stats">
        <span className="engcap-stat engcap-stat-green">
          <strong>{summary.introduced}</strong>
          <span>{t('engcap.ui.introduced')}</span>
        </span>
        <span className="engcap-stat engcap-stat-orange">
          <strong>{summary.inProgress}</strong>
          <span>{t('engcap.ui.inProgress')}</span>
        </span>
        <span className="engcap-stat engcap-stat-gray">
          <strong>{summary.notIntroduced}</strong>
          <span>{t('engcap.ui.notIntroduced')}</span>
        </span>
      </span>

      {summary.pendingVerification > 0 && (
        <span className="engcap-domain-pending">
          {summary.pendingVerification} {t('engcap.ui.pendingVerification')}
        </span>
      )}

      <span className="engcap-domain-action">
        {t('engcap.ui.openDomain')}
        <Icon name="arrow-up-right" size={12} />
      </span>
    </button>
  )
}
