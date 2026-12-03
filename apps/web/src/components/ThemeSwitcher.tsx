import { useI18n } from '../i18n'
import { useTheme } from '../theme/ThemeProvider'
import { cx } from '../utils'
import { Icon } from './Icon'

export function ThemeSwitcher() {
  const { theme, setTheme } = useTheme()
  const { t } = useI18n()
  const lightLabel = t('theme.lightProvisional')

  return (
    <div className="theme-switch" role="group" aria-label={t('theme.label')}>
      <button
        type="button"
        className={cx('theme-switch-option', theme === 'dark' && 'theme-switch-option-active')}
        aria-label={t('theme.dark')}
        aria-pressed={theme === 'dark'}
        title={t('theme.dark')}
        onClick={() => setTheme('dark')}
      >
        <Icon name="moon" size={12} />
      </button>
      <button
        type="button"
        className={cx('theme-switch-option', theme === 'light' && 'theme-switch-option-active')}
        aria-label={lightLabel}
        aria-pressed={theme === 'light'}
        title={lightLabel}
        onClick={() => setTheme('light')}
      >
        <Icon name="sun" size={12} />
      </button>
    </div>
  )
}
