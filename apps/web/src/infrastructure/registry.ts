import type { IconName } from '../components/Icon'
import type { MessageKey } from '../i18n/messages'
import { LANGFUSE_WEB_URL } from './constants'

export type RegistryStatus =
  | 'evaluate'
  | 'planned'
  | 'in-progress'
  | 'adopted'
  | 'rejected'

export type RegistryAccent =
  | 'blue'
  | 'purple'
  | 'cyan'
  | 'teal'
  | 'orange'

export type EcosystemGroup = 'third-party' | 'protocol'

export interface EcosystemEntry {
  id: string
  group: EcosystemGroup
  titleKey: MessageKey
  kindKey: MessageKey
  summaryKey: MessageKey
  status: RegistryStatus
  docsUrl: string
  icon: IconName
  accent: RegistryAccent
}

export interface RegistryDetail {
  id: string
  titleKey: MessageKey
  summaryKey: MessageKey
  status: RegistryStatus
  docsUrl: string
  domainIds?: string[]
  noteKeys: MessageKey[]
  localUrl?: string
}

export const ECOSYSTEM_GROUPS: Array<{
  id: EcosystemGroup
  titleKey: MessageKey
  descriptionKey: MessageKey
}> = [
  {
    id: 'third-party',
    titleKey: 'infrastructure.ecosystem.thirdPartyTitle',
    descriptionKey: 'infrastructure.ecosystem.thirdPartyDescription',
  },
  {
    id: 'protocol',
    titleKey: 'infrastructure.ecosystem.protocolTitle',
    descriptionKey: 'infrastructure.ecosystem.protocolDescription',
  },
]

export const ECOSYSTEM_ENTRIES: EcosystemEntry[] = [
  {
    id: 'langchain',
    group: 'third-party',
    titleKey: 'infrastructure.ecosystem.langchain.title',
    kindKey: 'infrastructure.ecosystem.langchain.kind',
    summaryKey: 'infrastructure.ecosystem.langchain.summary',
    status: 'planned',
    docsUrl: 'https://python.langchain.com/',
    icon: 'compose',
    accent: 'blue',
  },
  {
    id: 'langgraph',
    group: 'third-party',
    titleKey: 'infrastructure.ecosystem.langgraph.title',
    kindKey: 'infrastructure.ecosystem.langgraph.kind',
    summaryKey: 'infrastructure.ecosystem.langgraph.summary',
    status: 'evaluate',
    docsUrl: 'https://langchain-ai.github.io/langgraph/',
    icon: 'agent',
    accent: 'teal',
  },
  {
    id: 'langfuse',
    group: 'third-party',
    titleKey: 'infrastructure.ecosystem.langfuse.title',
    kindKey: 'infrastructure.ecosystem.langfuse.kind',
    summaryKey: 'infrastructure.ecosystem.langfuse.summary',
    status: 'adopted',
    docsUrl: 'https://langfuse.com/docs',
    icon: 'langfuse',
    accent: 'purple',
  },
  {
    id: 'mcp-adapters',
    group: 'protocol',
    titleKey: 'infrastructure.ecosystem.mcpAdapters.title',
    kindKey: 'infrastructure.ecosystem.mcpAdapters.kind',
    summaryKey: 'infrastructure.ecosystem.mcpAdapters.summary',
    status: 'evaluate',
    docsUrl: 'https://modelcontextprotocol.io/',
    icon: 'link',
    accent: 'cyan',
  },
  {
    id: 'a2a',
    group: 'protocol',
    titleKey: 'infrastructure.ecosystem.a2a.title',
    kindKey: 'infrastructure.ecosystem.a2a.kind',
    summaryKey: 'infrastructure.ecosystem.a2a.summary',
    status: 'evaluate',
    docsUrl: 'https://a2a-protocol.org/',
    icon: 'network',
    accent: 'blue',
  },
]

/** Explicitly excluded. LangSmith is not a recommendation or future plan. */
export const EXCLUDED_INFRASTRUCTURE: Array<{
  id: string
  status: RegistryStatus
}> = [{ id: 'langsmith', status: 'rejected' }]

export const REGISTRY_DETAILS: Record<string, RegistryDetail> = {
  langchain: {
    id: 'langchain',
    titleKey: 'infrastructure.ecosystem.langchain.title',
    summaryKey: 'infrastructure.detail.langchain.summary',
    status: 'planned',
    docsUrl: 'https://python.langchain.com/',
    // Retained as data for the Commit 3 capability grid; Commit 1 does not
    // render per-technology points on ecosystem detail pages.
    domainIds: ['llm', 'agent', 'harness', 'rag', 'evaluation', 'software-systems'],
    noteKeys: ['infrastructure.detail.langchain.note'],
  },
  langfuse: {
    id: 'langfuse',
    titleKey: 'infrastructure.ecosystem.langfuse.title',
    summaryKey: 'infrastructure.detail.langfuse.summary',
    status: 'adopted',
    docsUrl: 'https://langfuse.com/docs',
    noteKeys: [
      'infrastructure.detail.langfuse.note1',
      'infrastructure.detail.langfuse.note2',
      'infrastructure.detail.langfuse.localNote',
    ],
    localUrl: LANGFUSE_WEB_URL,
  },
  langgraph: {
    id: 'langgraph',
    titleKey: 'infrastructure.ecosystem.langgraph.title',
    summaryKey: 'infrastructure.detail.langgraph.summary',
    status: 'evaluate',
    docsUrl: 'https://langchain-ai.github.io/langgraph/',
    noteKeys: ['infrastructure.detail.langgraph.note'],
  },
  'mcp-adapters': {
    id: 'mcp-adapters',
    titleKey: 'infrastructure.ecosystem.mcpAdapters.title',
    summaryKey: 'infrastructure.detail.mcpAdapters.summary',
    status: 'evaluate',
    docsUrl: 'https://modelcontextprotocol.io/',
    noteKeys: ['infrastructure.detail.mcpAdapters.note'],
  },
  a2a: {
    id: 'a2a',
    titleKey: 'infrastructure.ecosystem.a2a.title',
    summaryKey: 'infrastructure.detail.a2a.summary',
    status: 'evaluate',
    docsUrl: 'https://a2a-protocol.org/',
    noteKeys: ['infrastructure.detail.a2a.note'],
  },
}

export function getRegistryDetail(
  id: string | undefined,
): RegistryDetail | undefined {
  if (!id) return undefined
  return REGISTRY_DETAILS[id]
}

export function getEcosystemEntry(
  id: string | undefined,
): EcosystemEntry | undefined {
  if (!id) return undefined
  return ECOSYSTEM_ENTRIES.find((entry) => entry.id === id)
}

export function infrastructureDetailTitleKey(
  id: string | undefined,
): MessageKey {
  return getRegistryDetail(id)?.titleKey ?? 'nav.ecosystemInfrastructure'
}
