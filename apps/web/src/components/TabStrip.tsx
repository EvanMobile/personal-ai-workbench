import type { WorkSession } from '../types'
import { cx } from '../utils'
import { Icon, type IconName } from './Icon'
import { useI18n } from '../i18n'

const sessionIcon: Record<WorkSession['kind'], IconName> = {
  dossier: 'folder-open',
}

interface TabStripProps {
  workSessions: WorkSession[]
  activeWorkSessionId: string | null
  onSelect: (id: string) => void
  onClose: (id: string) => void
  onNewCapture: () => void
}

export function TabStrip({
  workSessions,
  activeWorkSessionId,
  onSelect,
  onClose,
  onNewCapture,
}: TabStripProps) {
  const { t } = useI18n()
  return (
    <div className="tab-strip-wrap">
      <div className="tab-strip" role="tablist" aria-label={t('tabs.openTabs')}>
        {workSessions.length === 0 ? (
          <span className="tab-strip-empty">
            <Icon name="layers" size={12} />
            {t('tabs.noWorkSessions')}
          </span>
        ) : (
          workSessions.map((session) => {
            const active = session.id === activeWorkSessionId
            return (
              <div
                key={session.id}
                className={cx('editor-tab', active && 'editor-tab-active')}
                role="presentation"
              >
                <button
                  type="button"
                  className="editor-tab-main"
                  role="tab"
                  aria-selected={active}
                  title={session.title}
                  onClick={() => onSelect(session.id)}
                >
                  <Icon name={sessionIcon[session.kind]} size={12} className="tab-icon" />
                  <span className="editor-tab-title">{session.title}</span>
                </button>
                <button
                  type="button"
                  className="editor-tab-close"
                  aria-label={t('tabs.close', { title: session.title })}
                  onClick={(event) => {
                    event.stopPropagation()
                    onClose(session.id)
                  }}
                >
                  <Icon name="x" size={10} />
                </button>
              </div>
            )
          })
        )}
      </div>
      <button
        type="button"
        className="tab-add"
        onClick={onNewCapture}
        title={t('tabs.newCapture')}
        aria-label={t('tabs.newCapture')}
      >
        <Icon name="plus" size={13} />
      </button>
    </div>
  )
}
