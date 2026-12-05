import { useState, type ReactNode } from 'react'
import { EngineeringStatusLight } from '../components/infrastructure/EngineeringStatusLight'
import { EmptyState, MicroLabel, ViewHeader } from '../components/ui'
import { useI18n } from '../i18n'
import type { MessageKey } from '../i18n/messages'
import {
  getEngineeringDomain,
  getPrimaryCapability,
  type CapabilityInternalStatus,
  type CapabilityStrategy,
  type PrimaryCapability,
  type RequirementAttribute,
  type RequirementEvidenceType,
  type RequirementVerification,
  type SubCapabilityKind,
} from '../infrastructure/engineeringCapabilities'
import type { OpenView } from '../types'
import { cx } from '../utils'

const STATUS_KEY: Record<CapabilityInternalStatus, MessageKey> = {
  introduced: 'engcap.ui.internalStatus.introduced',
  'in-progress': 'engcap.ui.internalStatus.inProgress',
  planned: 'engcap.ui.internalStatus.planned',
  evaluate: 'engcap.ui.internalStatus.evaluate',
  rejected: 'engcap.ui.internalStatus.rejected',
  insufficient: 'engcap.ui.internalStatus.insufficient',
}

const STRATEGY_KEY: Record<CapabilityStrategy, MessageKey> = {
  core: 'engcap.ui.strategy.core',
  planned: 'engcap.ui.strategy.planned',
  conditional: 'engcap.ui.strategy.conditional',
  optional: 'engcap.ui.strategy.optional',
  excluded: 'engcap.ui.strategy.excluded',
}

const ATTRIBUTE_KEY: Record<RequirementAttribute, MessageKey> = {
  'core-required': 'engcap.ui.attr.coreRequired',
  'high-frequency': 'engcap.ui.attr.highFrequency',
  'foundational-engineering': 'engcap.ui.attr.foundational',
  'advanced-specialization': 'engcap.ui.attr.advanced',
}

const EVIDENCE_KEY: Record<RequirementEvidenceType, MessageKey> = {
  'jd-evidence': 'engcap.ui.evidenceType.jd',
  'industry-engineering-evidence': 'engcap.ui.evidenceType.industry',
  'expert-judgment': 'engcap.ui.evidenceType.expert',
}

const VERIFICATION_KEY: Record<RequirementVerification, MessageKey> = {
  verified: 'engcap.ui.verification.verified',
  'pending-sample': 'engcap.ui.verification.pendingSample',
}

const KIND_KEY: Record<SubCapabilityKind, MessageKey> = {
  capability: 'engcap.ui.kind.capability',
  parameter: 'engcap.ui.kind.parameter',
  concept: 'engcap.ui.kind.concept',
  technology: 'engcap.ui.kind.technology',
}

export function InfrastructureDomainView({
  domainId,
  openView,
}: {
  domainId: string
  openView: OpenView
}) {
  const { t } = useI18n()
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const domain = getEngineeringDomain(domainId)
  const backToCapabilities = () =>
    openView('infrastructure-capabilities', undefined, t('engcap.ui.title'))

  if (!domain) {
    return (
      <div className="view-scroll">
        <div className="view-inner registry-page">
          <ViewHeader
            eyebrow={t('engcap.ui.eyebrow')}
            title={t('engcap.ui.unknownTitle')}
            description={t('engcap.ui.unknownBody')}
            back={{
              label: t('engcap.ui.back'),
              onClick: backToCapabilities,
            }}
          />
          <EmptyState
            icon="alert"
            title={t('engcap.ui.unknownTitle')}
            description={t('engcap.ui.unknownBody')}
            action={
              <button
                type="button"
                className="button primary"
                onClick={backToCapabilities}
              >
                {t('engcap.ui.unknownAction')}
              </button>
            }
          />
        </div>
      </div>
    )
  }

  const selected =
    domain.primaryCapabilities.find(
      (capability) => capability.id === selectedId,
    ) ?? null

  return (
    <div className="view-scroll">
      <div className="view-inner registry-page">
        <ViewHeader
          eyebrow={t('engcap.ui.eyebrow')}
          title={t(domain.nameEnKey)}
          description={t(domain.summaryKey)}
          back={{
            label: t('engcap.ui.back'),
            onClick: backToCapabilities,
          }}
          actions={
            <div className="engcap-domain-head-meta">
              <span>{t(domain.nameZhKey)}</span>
              <span>
                {t('engcap.ui.domainCount', {
                  count: domain.primaryCapabilities.length,
                })}
              </span>
            </div>
          }
        />

        <div className="engcap-detail-layout">
          <section className="engcap-map-panel" aria-label={t('engcap.ui.title')}>
            <div className="engcap-capability-map">
              {domain.primaryCapabilities.map((capability) => {
                const isSelected = capability.id === selectedId
                return (
                  <button
                    type="button"
                    key={capability.id}
                    className={cx(
                      'engcap-capability-item',
                      isSelected && 'engcap-capability-item-selected',
                    )}
                    aria-pressed={isSelected}
                    onClick={() =>
                      setSelectedId(isSelected ? null : capability.id)
                    }
                  >
                    <span className="engcap-capability-id">
                      {capability.id}
                    </span>
                    <span className="engcap-capability-name">
                      {t(capability.nameKey)}
                    </span>
                    <EngineeringStatusLight status={capability.status} />
                  </button>
                )
              })}
            </div>
            <p className="engcap-map-hint">{t('engcap.ui.collapseHint')}</p>
          </section>

          <section className="engcap-detail-panel">
            {selected ? (
              <CapabilityDetail capability={selected} />
            ) : (
              <div className="engcap-detail-empty">
                <MicroLabel>{t('engcap.ui.identity')}</MicroLabel>
                <p>{t('engcap.ui.selectPrompt')}</p>
              </div>
            )}
          </section>
        </div>

        <p className="registry-footnote">{t('engcap.ui.baselineNote')}</p>
      </div>
    </div>
  )
}

function CapabilityDetail({
  capability,
}: {
  capability: PrimaryCapability
}) {
  const { t } = useI18n()
  const domain = getEngineeringDomain(capability.domainId)
  const crossLinks = capability.crossDomainLinks
    .map((id) => getPrimaryCapability(id))
    .filter((item): item is PrimaryCapability => Boolean(item))

  return (
    <article className="engcap-detail">
      <header className="engcap-detail-hero">
        <div className="engcap-detail-hero-top">
          <MicroLabel>{t('engcap.ui.identity')}</MicroLabel>
          <EngineeringStatusLight status={capability.status} withLabel />
        </div>
        <h2 className="engcap-detail-title">{t(capability.nameKey)}</h2>
        <p className="engcap-detail-en">{capability.nameEn}</p>
        <dl className="engcap-meta-grid">
          <MetaRow label={t('engcap.ui.stableId')}>{capability.id}</MetaRow>
          {capability.legacyIds?.length ? (
            <MetaRow label={t('engcap.ui.legacyId')}>
              {capability.legacyIds.join(', ')}
            </MetaRow>
          ) : null}
          <MetaRow label={t('engcap.ui.domain')}>
            {domain
              ? `${t(domain.nameEnKey)} · ${t(domain.nameZhKey)}`
              : capability.domainId}
          </MetaRow>
          <MetaRow label={t('engcap.ui.status')}>
            {t(STATUS_KEY[capability.status])}
          </MetaRow>
        </dl>
      </header>

      <section className="engcap-detail-section">
        <MicroLabel>{t('engcap.ui.responsibilitySection')}</MicroLabel>
        <DetailRow label={t('engcap.ui.oneLineResponsibility')}>
          <p>{t(capability.responsibilityKey)}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.detailedResponsibility')}>
          <p>{t(capability.responsibilityDetailKey)}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.responsible')}>
          <p>{t(capability.boundaries.responsibleKey)}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.notResponsible')}>
          <p>{t(capability.boundaries.notResponsibleKey)}</p>
        </DetailRow>
      </section>

      <section className="engcap-detail-section">
        <MicroLabel>{t('engcap.ui.compositionSection')}</MicroLabel>
        <DetailRow label={t('engcap.ui.subCapabilities')}>
          {capability.subCapabilities.length > 0 ? (
            <ul className="engcap-subcap-list">
              {capability.subCapabilities.map((sub) => (
                <li key={sub.id}>
                  <span className="engcap-subcap-name">{sub.nameKey}</span>
                  <span className="engcap-subcap-kind">
                    {t(KIND_KEY[sub.kind])}
                  </span>
                </li>
              ))}
            </ul>
          ) : (
            <p>{t('engcap.ui.noSubCapabilities')}</p>
          )}
        </DetailRow>
        <DetailRow label={t('engcap.ui.crossDomainLinks')}>
          {crossLinks.length > 0 ? (
            <ul className="engcap-link-list">
              {crossLinks.map((link) => (
                <li key={link.id}>
                  <span className="engcap-link-id">{link.id}</span>
                  <span>{t(link.nameKey)}</span>
                </li>
              ))}
            </ul>
          ) : (
            <p>{t('engcap.ui.noCrossDomainLinks')}</p>
          )}
        </DetailRow>
        <DetailRow label={t('engcap.ui.knowledgeRefs')}>
          <p>{t('engcap.ui.noKnowledgeRefs')}</p>
        </DetailRow>
      </section>

      <section className="engcap-detail-section">
        <MicroLabel>{t('engcap.ui.industrySection')}</MicroLabel>
        <DetailRow label={t('engcap.ui.industryRequirement')}>
          <div className="engcap-chip-row">
            {capability.requirementAttributes.map((attribute) => (
              <span className="engcap-chip" key={attribute}>
                {t(ATTRIBUTE_KEY[attribute])}
              </span>
            ))}
          </div>
        </DetailRow>
        <DetailRow label={t('engcap.ui.evidenceType')}>
          <p>{t(EVIDENCE_KEY[capability.evidenceType])}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.evidenceNote')}>
          <p>{t(capability.evidenceNoteKey)}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.verification')}>
          <p>{t(VERIFICATION_KEY[capability.verificationStatus])}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.adoptionStrategy')}>
          <p>{t(STRATEGY_KEY[capability.adoptionStrategy])}</p>
        </DetailRow>
        <DetailRow label={t('engcap.ui.adoptionStatus')}>
          <p>{t(STATUS_KEY[capability.status])}</p>
        </DetailRow>
        {capability.strategyNoteKey ? (
          <DetailRow label={t('engcap.ui.strategyNote')}>
            <p>{t(capability.strategyNoteKey)}</p>
          </DetailRow>
        ) : null}
        <DetailRow label={t('engcap.ui.statusNote')}>
          <p>{t(capability.statusNoteKey)}</p>
        </DetailRow>
        {capability.ownerDecisionRequired ? (
          <div className="engcap-owner-note">
            <strong>{t('engcap.ui.ownerDecision')}</strong>
            <p>{t('engcap.ui.ownerDecisionHint')}</p>
          </div>
        ) : null}
        {capability.status === 'insufficient' ? (
          <p className="engcap-pending-hint">{t('engcap.ui.pendingHint')}</p>
        ) : null}
      </section>
    </article>
  )
}

function MetaRow({
  label,
  children,
}: {
  label: string
  children: ReactNode
}) {
  return (
    <div className="engcap-meta-row">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function DetailRow({
  label,
  children,
}: {
  label: string
  children: ReactNode
}) {
  return (
    <div className="engcap-detail-row">
      <span className="engcap-detail-label">{label}</span>
      <div className="engcap-detail-value">{children}</div>
    </div>
  )
}
