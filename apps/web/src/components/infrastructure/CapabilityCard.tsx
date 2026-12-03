import { useI18n } from '../../i18n'
import type { CapabilityDomain } from '../../infrastructure/registry'
import { Icon } from '../Icon'
import { RegistryStatusBadge } from './RegistryStatusBadge'

export function CapabilityCard({ domain }: { domain: CapabilityDomain }) {
  const { t } = useI18n()

  return (
    <article className="registry-domain-card">
      <div className="registry-domain-top">
        <span className="registry-domain-index">{domain.index}</span>
        <span className="registry-domain-icon">
          <Icon name={domain.icon} size={17} />
        </span>
        <div className="registry-domain-heading">
          <h3>{t(domain.titleKey)}</h3>
          <p>{t(domain.subtitleKey)}</p>
        </div>
        <RegistryStatusBadge status={domain.status} />
      </div>
      <div className="registry-domain-rule" />
      <ul className="registry-capability-list">
        {domain.capabilities.map((capability) => (
          <li className="registry-capability-row" key={capability.id}>
            <span>{t(capability.labelKey)}</span>
            <RegistryStatusBadge status={capability.status} compact />
          </li>
        ))}
      </ul>
    </article>
  )
}
