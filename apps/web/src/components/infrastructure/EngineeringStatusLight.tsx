import type { MessageKey } from '../../i18n/messages'
import { useI18n } from '../../i18n'
import {
  capabilityLight,
  type CapabilityInternalStatus,
  type FeLight,
} from '../../infrastructure/engineeringCapabilities'
import { cx } from '../../utils'

const LIGHT_LABEL_KEY: Record<FeLight, MessageKey> = {
  green: 'engcap.ui.feLight.green',
  orange: 'engcap.ui.feLight.orange',
  gray: 'engcap.ui.feLight.gray',
}

/**
 * One status light per primary capability. The light is derived from the
 * Baseline internal status; it is never derived from a sub-capability.
 */
export function EngineeringStatusLight({
  status,
  withLabel = false,
}: {
  status: CapabilityInternalStatus
  withLabel?: boolean
}) {
  const { t } = useI18n()
  const light = capabilityLight(status)
  const pending = status === 'insufficient'
  const label = pending
    ? `${t(LIGHT_LABEL_KEY[light])} · ${t('engcap.ui.pendingVerification')}`
    : t(LIGHT_LABEL_KEY[light])

  return (
    <span
      className={cx('engcap-status', `engcap-status-${light}`)}
      role="img"
      aria-label={label}
      title={label}
    >
      <span className="engcap-status-dot" aria-hidden="true" />
      {withLabel && (
        <span className="engcap-status-label">{t(LIGHT_LABEL_KEY[light])}</span>
      )}
      {pending && (
        <span className="engcap-pending">
          {t('engcap.ui.pendingVerification')}
        </span>
      )}
    </span>
  )
}
