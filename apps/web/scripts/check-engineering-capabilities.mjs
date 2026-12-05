import assert from 'node:assert/strict'
import test from 'node:test'
import {
  ENGINEERING_CAPABILITIES,
  ENGINEERING_DOMAINS,
  capabilityLight,
  getLegacyCapabilityMapping,
  getPrimaryCapability,
  legacyDomainTarget,
  summarizeDomain,
  validateEngineeringCapabilities,
} from '../src/infrastructure/engineeringCapabilities.ts'
import { messages } from '../src/i18n/messages.ts'

const countBy = (values) =>
  values.reduce((acc, value) => {
    acc[value] = (acc[value] ?? 0) + 1
    return acc
  }, {})

const BASELINE_CROSS_DOMAIN_LINKS = {
  "LLM-01": ["HARNESS-12", "HARNESS-06", "SWE-05", "SWE-06"],
  "LLM-02": ["LLM-09", "HARNESS-11", "EVAL-02"],
  "LLM-03": ["SWE-10", "SWE-11", "HARNESS-04"],
  "LLM-04": ["EVAL-02", "LLM-05", "AGENT-01"],
  "LLM-05": ["AGENT-MEM", "HARNESS-01", "HARNESS-11", "RAG-06"],
  "LLM-07": ["AGENT-05", "HARNESS-02", "HARNESS-06", "SWE-02"],
  "LLM-08": ["LLM-12", "SWE-04", "EVAL-02"],
  "LLM-09": ["AGENT-06", "AGENT-07", "LLM-10", "LLM-11"],
  "LLM-10": ["HARNESS-06", "SWE-07", "EVAL-02", "LLM-09"],
  "LLM-11": ["HARNESS-11", "SWE-03", "SWE-08", "EVAL-02", "EVAL-07"],
  "LLM-12": ["LLM-01", "SWE-05", "EVAL-02", "HARNESS-12"],
  "AGENT-01": ["LLM-04", "HARNESS-01", "HARNESS-03", "SWE-01"],
  "AGENT-02": ["AGENT-03", "AGENT-04", "AGENT-06", "HARNESS-07", "EVAL-04"],
  "AGENT-03": ["AGENT-04", "AGENT-05", "LLM-02", "HARNESS-07", "EVAL-04"],
  "AGENT-04": ["AGENT-03", "AGENT-05", "HARNESS-07", "EVAL-04"],
  "AGENT-05": ["LLM-07", "HARNESS-02", "HARNESS-06", "AGENT-04", "AGENT-06"],
  "AGENT-06": ["AGENT-04", "AGENT-07", "SWE-04", "HARNESS-07"],
  "AGENT-07": ["AGENT-01", "AGENT-06", "LLM-09", "HARNESS-12", "EVAL-04"],
  "AGENT-08": ["HARNESS-10", "HARNESS-06", "EVAL-06"],
  "AGENT-09": ["AGENT-01", "AGENT-05", "AGENT-06", "HARNESS-02", "SWE-01"],
  "AGENT-10": ["AGENT-04", "AGENT-06", "HARNESS-08", "SWE-07", "EVAL-06"],
  "AGENT-MEM": ["LLM-05", "HARNESS-03", "RAG-06", "RAG-07", "SWE-03"],
  "HARNESS-01": ["AGENT-MEM", "LLM-05", "HARNESS-11", "RAG-06"],
  "HARNESS-02": ["LLM-07", "AGENT-05", "HARNESS-06", "HARNESS-12"],
  "HARNESS-03": ["AGENT-MEM", "SWE-03", "HARNESS-08", "AGENT-06"],
  "HARNESS-04": ["HARNESS-05", "HARNESS-06", "SWE-10"],
  "HARNESS-05": ["HARNESS-04", "HARNESS-06", "SWE-10"],
  "HARNESS-06": ["HARNESS-02", "HARNESS-10", "SWE-06", "LLM-10"],
  "HARNESS-07": ["AGENT-04", "HARNESS-08", "HARNESS-11", "SWE-07"],
  "HARNESS-08": ["HARNESS-03", "HARNESS-07", "AGENT-10", "SWE-03"],
  "HARNESS-09": ["SWE-08", "EVAL-04", "EVAL-06", "HARNESS-07"],
  "HARNESS-10": ["AGENT-08", "HARNESS-06", "SWE-06"],
  "HARNESS-11": ["LLM-11", "SWE-03", "SWE-08", "SWE-12", "EVAL-02", "EVAL-07"],
  "HARNESS-12": ["LLM-01", "HARNESS-02"],
  "RAG-01": ["SWE-12", "RAG-02", "SWE-03"],
  "RAG-02": ["RAG-01", "RAG-03"],
  "RAG-03": ["RAG-02", "RAG-04", "SWE-03", "LLM-01"],
  "RAG-04": ["RAG-03", "RAG-05", "RAG-06", "EVAL-03", "SWE-11"],
  "RAG-05": ["RAG-04", "RAG-06", "EVAL-03", "LLM-01"],
  "RAG-06": ["RAG-04", "RAG-05", "LLM-05", "HARNESS-11", "EVAL-03"],
  "RAG-07": ["AGENT-MEM", "HARNESS-03", "RAG-04", "RAG-06", "EVAL-03"],
  "EVAL-01": ["EVAL-05", "EVAL-07", "RAG-01", "RAG-02", "SWE-03"],
  "EVAL-02": ["LLM-04", "LLM-09", "LLM-10", "EVAL-05", "EVAL-07"],
  "EVAL-03": ["RAG-04", "RAG-05", "RAG-06", "EVAL-01", "EVAL-05", "EVAL-07", "EVAL-08"],
  "EVAL-04": ["AGENT-01", "AGENT-02", "AGENT-03", "AGENT-04", "AGENT-05", "AGENT-06", "AGENT-07", "AGENT-08", "AGENT-09", "AGENT-10", "HARNESS-07", "HARNESS-08", "HARNESS-09", "EVAL-05", "EVAL-06", "EVAL-07", "EVAL-08"],
  "EVAL-05": ["EVAL-02", "EVAL-03", "EVAL-04", "EVAL-07", "SWE-09"],
  "EVAL-06": ["EVAL-02", "EVAL-03", "EVAL-04", "HARNESS-09", "SWE-08"],
  "EVAL-07": ["EVAL-01", "EVAL-02", "EVAL-03", "EVAL-04", "EVAL-05", "EVAL-06", "SWE-03"],
  "EVAL-08": ["EVAL-01", "EVAL-02", "EVAL-03", "EVAL-04", "EVAL-05", "EVAL-06", "EVAL-07", "SWE-09", "SWE-08"],
  "SWE-01": ["SWE-02", "SWE-03", "SWE-04", "HARNESS-01"],
  "SWE-02": ["SWE-03", "SWE-06", "SWE-09", "LLM-07", "HARNESS-02"],
  "SWE-03": ["HARNESS-03", "RAG-03", "EVAL-07"],
  "SWE-04": ["HARNESS-03", "HARNESS-07", "HARNESS-08", "EVAL-07"],
  "SWE-05": ["LLM-01", "HARNESS-06", "SWE-06", "SWE-10"],
  "SWE-06": ["HARNESS-06", "LLM-10", "EVAL-02", "SWE-05", "SWE-10"],
  "SWE-07": ["HARNESS-07", "HARNESS-08", "LLM-10", "AGENT-10", "SWE-04", "SWE-10"],
  "SWE-08": ["HARNESS-09", "EVAL-04", "EVAL-06"],
  "SWE-09": ["SWE-01", "SWE-02", "SWE-03", "SWE-04", "SWE-10", "EVAL-08"],
  "SWE-10": ["SWE-04", "SWE-05", "SWE-06", "SWE-07", "SWE-08", "SWE-11", "HARNESS-04"],
  "SWE-11": ["LLM-11", "HARNESS-11", "SWE-03", "SWE-08"],
  "SWE-12": ["SWE-03", "RAG-01"],
}

test('six domains with the Baseline counts', () => {
  assert.equal(ENGINEERING_DOMAINS.length, 6)
  assert.deepEqual(
    ENGINEERING_DOMAINS.map((domain) => domain.primaryCapabilities.length),
    [11, 11, 12, 7, 8, 12],
  )
  assert.equal(ENGINEERING_CAPABILITIES.length, 61)
})

test('capability ids are globally unique', () => {
  const ids = ENGINEERING_CAPABILITIES.map((capability) => capability.id)
  assert.equal(new Set(ids).size, ids.length)
  assert.ok(!ids.includes('LLM-06'))
})

test('AGENT-MEM keeps the LLM-06 legacy id', () => {
  const memory = getPrimaryCapability('AGENT-MEM')
  assert.ok(memory)
  assert.deepEqual(memory.legacyIds, ['LLM-06'])
  assert.equal(getLegacyCapabilityMapping('LLM-06')?.id, 'AGENT-MEM')
})

test('internal status distribution matches Baseline v1.0.1', () => {
  assert.deepEqual(countBy(ENGINEERING_CAPABILITIES.map((c) => c.status)), {
    introduced: 1,
    'in-progress': 15,
    planned: 27,
    evaluate: 10,
    insufficient: 8,
  })
})

test('adoption strategy distribution matches Baseline v1.0.1', () => {
  assert.deepEqual(
    countBy(ENGINEERING_CAPABILITIES.map((c) => c.adoptionStrategy)),
    { core: 43, planned: 9, conditional: 6, optional: 3 },
  )
})

test('requirement attributes match Baseline v1.0.1', () => {
  const attributes = countBy(
    ENGINEERING_CAPABILITIES.flatMap((c) => c.requirementAttributes),
  )
  assert.deepEqual(attributes, {
    'core-required': 43,
    'foundational-engineering': 12,
    'advanced-specialization': 6,
  })
  for (const capability of ENGINEERING_CAPABILITIES) {
    assert.equal(capability.evidenceType, 'expert-judgment')
    assert.equal(capability.verificationStatus, 'pending-sample')
  }
})

test('domain summaries are derived from primary capabilities', () => {
  for (const domain of ENGINEERING_DOMAINS) {
    assert.ok(!('status' in domain), `${domain.id} must not own a status`)
    const summary = summarizeDomain(domain)
    const total =
      summary.introduced + summary.inProgress + summary.notIntroduced
    assert.equal(total, domain.primaryCapabilities.length)
    assert.equal(
      summary.pendingVerification,
      domain.primaryCapabilities.filter((c) => c.status === 'insufficient')
        .length,
    )
  }
  assert.deepEqual(summarizeDomain(ENGINEERING_DOMAINS[0]), {
    introduced: 0,
    inProgress: 3,
    notIntroduced: 8,
    pendingVerification: 2,
  })
  assert.deepEqual(summarizeDomain(ENGINEERING_DOMAINS[5]), {
    introduced: 1,
    inProgress: 10,
    notIntroduced: 1,
    pendingVerification: 0,
  })
})

test('status light mapping has only three lights', () => {
  assert.equal(capabilityLight('introduced'), 'green')
  assert.equal(capabilityLight('in-progress'), 'orange')
  assert.equal(capabilityLight('planned'), 'gray')
  assert.equal(capabilityLight('evaluate'), 'gray')
  assert.equal(capabilityLight('rejected'), 'gray')
  assert.equal(capabilityLight('insufficient'), 'gray')
})

test('sub-capability kinds use all four categories', () => {
  const kinds = ENGINEERING_CAPABILITIES.flatMap((capability) =>
    capability.subCapabilities.map((sub) => sub.kind),
  )
  assert.equal(kinds.length, 628)
  assert.deepEqual(countBy(kinds), {
    capability: 448,
    parameter: 17,
    concept: 84,
    technology: 79,
  })
})

test('known parameters remain parameters', () => {
  const parameters = new Set(
    ENGINEERING_CAPABILITIES.flatMap((capability) =>
      capability.subCapabilities,
    )
      .filter((sub) => sub.kind === 'parameter')
      .map((sub) => sub.nameKey),
  )
  for (const name of [
    'Temperature',
    'Top-P',
    'Max Output Tokens',
    'Execution Time Budget',
    'Resource Quota',
  ]) {
    assert.ok(parameters.has(name), `${name} must stay parameter`)
  }
})

test('known technologies are not classified as capability', () => {
  const kindOf = (name) =>
    ENGINEERING_CAPABILITIES.flatMap((capability) => capability.subCapabilities)
      .find((sub) => sub.nameKey === name)?.kind
  for (const name of [
    'LoRA',
    'BM25',
    'Docker',
    'REST API',
    'Semantic Chunking',
    'Cross-Encoder Reranking',
    'LLM-as-a-Judge',
  ]) {
    assert.equal(kindOf(name), 'technology', `${name} must be technology`)
  }
})

test('known concepts are not classified as capability', () => {
  const kindOf = (name) =>
    ENGINEERING_CAPABILITIES.flatMap((capability) => capability.subCapabilities)
      .find((sub) => sub.nameKey === name)?.kind
  for (const name of [
    'Least Privilege',
    'Idempotency',
    'ReAct Pattern',
    'Circuit Breaker',
    'Faithfulness',
  ]) {
    assert.equal(kindOf(name), 'concept', `${name} must be concept`)
  }
})

test('cross-domain links match the expanded Baseline mapping', () => {
  for (const capability of ENGINEERING_CAPABILITIES) {
    assert.deepEqual(
      capability.crossDomainLinks,
      BASELINE_CROSS_DOMAIN_LINKS[capability.id],
      capability.id,
    )
  }
})

test('cross-domain links are valid primary capability ids', () => {
  const ids = new Set(ENGINEERING_CAPABILITIES.map((capability) => capability.id))
  for (const [id, links] of Object.entries(BASELINE_CROSS_DOMAIN_LINKS)) {
    for (const link of links) {
      assert.ok(ids.has(link), `${id} -> ${link}`)
    }
  }
})

test('cross-domain link totals match the Baseline', () => {
  const total = ENGINEERING_CAPABILITIES.reduce(
    (sum, capability) => sum + capability.crossDomainLinks.length,
    0,
  )
  assert.equal(total, 277)
  const perDomain = {}
  for (const capability of ENGINEERING_CAPABILITIES) {
    perDomain[capability.domainId] =
      (perDomain[capability.domainId] ?? 0) + capability.crossDomainLinks.length
  }
  assert.deepEqual(perDomain, {
    llm: 41,
    agent: 50,
    harness: 45,
    rag: 28,
    evaluation: 60,
    'software-systems': 53,
  })
})

test('non-capability references are not fabricated as links', () => {
  const forbidden = new Set([
    'ADR-0001',
    'M04',
    'M05',
    'Cost Management',
    'Ecosystem',
    'Evaluation Run',
    'Local Operations',
    '全部领域的模块边界',
    '部署/运维',
    'DingTalk 集成',
  ])
  for (const capability of ENGINEERING_CAPABILITIES) {
    for (const link of capability.crossDomainLinks) {
      assert.ok(!forbidden.has(link), `${capability.id} -> ${link}`)
    }
  }
})

test('registry data passes its own integrity validation', () => {
  assert.deepEqual(validateEngineeringCapabilities(), [])
})

test('every registry message key exists in both locales', () => {
  const keys = new Set()
  for (const domain of ENGINEERING_DOMAINS) {
    keys.add(domain.nameEnKey)
    keys.add(domain.nameZhKey)
    keys.add(domain.summaryKey)
    for (const capability of domain.primaryCapabilities) {
      for (const field of [
        'nameKey',
        'responsibilityKey',
        'responsibilityDetailKey',
        'evidenceNoteKey',
        'statusNoteKey',
      ]) {
        keys.add(capability[field])
      }
      keys.add(capability.boundaries.responsibleKey)
      keys.add(capability.boundaries.notResponsibleKey)
      if (capability.strategyNoteKey) keys.add(capability.strategyNoteKey)
    }
  }
  for (const key of keys) {
    assert.equal(typeof messages['zh-CN'][key], 'string', `zh missing ${key}`)
    assert.equal(typeof messages['en-US'][key], 'string', `en missing ${key}`)
  }
})

test('legacy eight-domain routes never render the retired taxonomy', () => {
  assert.deepEqual(legacyDomainTarget('document-processing'), {
    legacy: true,
    domainId: 'rag',
  })
  assert.deepEqual(legacyDomainTarget('retrievers'), {
    legacy: true,
    domainId: 'rag',
  })
  for (const id of [
    'models',
    'vector-stores',
    'tools',
    'agents',
    'composition',
    'memory-context',
  ]) {
    assert.deepEqual(legacyDomainTarget(id), { legacy: true, domainId: null })
  }
  assert.equal(legacyDomainTarget('llm'), null)
})
