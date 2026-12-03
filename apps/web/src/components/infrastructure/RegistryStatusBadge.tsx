import type { MessageKey } from '../../i18n/messages'
import { useI18n } from '../../i18n'
import type { RegistryStatus } from '../../infrastructure/registry'
import { cx } from '../../utils'

const STATUS_META: Record<
  RegistryStatus,
  { labelKey: MessageKey; className: string }
> = {
  evaluate: {
    labelKey: 'infrastructure.registry.status.evaluate',
    className: 'registry-status-evaluate',
  },
  planned: {
    labelKey: 'infrastructure.registry.status.planned',
    className: 'registry-status-planned',
  },
  'in-progress': {
    labelKey: 'infrastructure.registry.status.inProgress',
    className: 'registry-status-in-progress',
  },
  adopted: {
    labelKey: 'infrastructure.registry.status.adopted',
    className: 'registry-status-adopted',
  },
  rejected: {
    labelKey: 'infrastructure.registry.status.rejected',
    className: 'registry-status-rejected',
  },
}

export function RegistryStatusBadge({
  status,
  compact = false,
}: {
  status: RegistryStatus
  compact?: boolean
}) {
  const { t } = useI18n()
  const meta = STATUS_META[status]

  return (
    <span
      className={cx(
        'registry-status-badge',
        meta.className,
        compact && 'registry-status-badge-compact',
      )}
    >
      {t(meta.labelKey)}
    </span>
  )
}
