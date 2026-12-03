import type { IconName } from '../components/Icon'
import type { MessageKey } from '../i18n/messages'
import { LANGFUSE_WEB_URL } from './constants'

export type RegistryStatus =
  | 'evaluate'
  | 'planned'
  | 'in-progress'
  | 'adopted'
  | 'rejected'

export interface CapabilityEntry {
  id: string
  labelKey: MessageKey
  status: RegistryStatus
}

export interface CapabilityDomain {
  id: string
  index: string
  icon: IconName
  titleKey: MessageKey
  subtitleKey: MessageKey
  status: RegistryStatus
  capabilities: CapabilityEntry[]
}

export interface EcosystemEntry {
  id: string
  titleKey: MessageKey
  kindKey: MessageKey
  summaryKey: MessageKey
  status: RegistryStatus
  docsUrl: string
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

export const REGISTRY_STATUSES: RegistryStatus[] = [
  'evaluate',
  'planned',
  'in-progress',
  'adopted',
  'rejected',
]

export const CAPABILITY_DOMAINS: CapabilityDomain[] = [
  {
    id: 'document-processing',
    index: '01',
    icon: 'documents',
    titleKey: 'infrastructure.domain.documentProcessing.title',
    subtitleKey: 'infrastructure.domain.documentProcessing.subtitle',
    status: 'in-progress',
    capabilities: [
      {
        id: 'document-loaders',
        labelKey: 'infrastructure.domain.documentProcessing.documentLoaders',
        status: 'in-progress',
      },
      {
        id: 'text-splitters',
        labelKey: 'infrastructure.domain.documentProcessing.textSplitters',
        status: 'in-progress',
      },
      {
        id: 'document-transformers',
        labelKey: 'infrastructure.domain.documentProcessing.documentTransformers',
        status: 'evaluate',
      },
      {
        id: 'document-objects',
        labelKey: 'infrastructure.domain.documentProcessing.documentObjects',
        status: 'in-progress',
      },
    ],
  },
  {
    id: 'models',
    index: '02',
    icon: 'model',
    titleKey: 'infrastructure.domain.models.title',
    subtitleKey: 'infrastructure.domain.models.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'chat-models',
        labelKey: 'infrastructure.domain.models.chatModels',
        status: 'evaluate',
      },
      {
        id: 'llms',
        labelKey: 'infrastructure.domain.models.llms',
        status: 'evaluate',
      },
      {
        id: 'embedding-models',
        labelKey: 'infrastructure.domain.models.embeddingModels',
        status: 'evaluate',
      },
      {
        id: 'model-integrations',
        labelKey: 'infrastructure.domain.models.modelIntegrations',
        status: 'evaluate',
      },
    ],
  },
  {
    id: 'vector-stores',
    index: '03',
    icon: 'vector',
    titleKey: 'infrastructure.domain.vectorStores.title',
    subtitleKey: 'infrastructure.domain.vectorStores.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'vector-store-interfaces',
        labelKey: 'infrastructure.domain.vectorStores.vectorStoreInterfaces',
        status: 'evaluate',
      },
      {
        id: 'similarity-search',
        labelKey: 'infrastructure.domain.vectorStores.similaritySearch',
        status: 'evaluate',
      },
      {
        id: 'metadata-filtering',
        labelKey: 'infrastructure.domain.vectorStores.metadataFiltering',
        status: 'evaluate',
      },
      {
        id: 'store-integrations',
        labelKey: 'infrastructure.domain.vectorStores.storeIntegrations',
        status: 'evaluate',
      },
    ],
  },
  {
    id: 'retrievers',
    index: '04',
    icon: 'retriever',
    titleKey: 'infrastructure.domain.retrievers.title',
    subtitleKey: 'infrastructure.domain.retrievers.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'vector-retrievers',
        labelKey: 'infrastructure.domain.retrievers.vectorRetrievers',
        status: 'evaluate',
      },
      {
        id: 'multi-query-retrieval',
        labelKey: 'infrastructure.domain.retrievers.multiQueryRetrieval',
        status: 'evaluate',
      },
      {
        id: 'hybrid-retrieval-patterns',
        labelKey: 'infrastructure.domain.retrievers.hybridRetrievalPatterns',
        status: 'evaluate',
      },
      {
        id: 'retriever-interfaces',
        labelKey: 'infrastructure.domain.retrievers.retrieverInterfaces',
        status: 'evaluate',
      },
    ],
  },
  {
    id: 'tools',
    index: '05',
    icon: 'tool',
    titleKey: 'infrastructure.domain.tools.title',
    subtitleKey: 'infrastructure.domain.tools.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'tool-interfaces',
        labelKey: 'infrastructure.domain.tools.toolInterfaces',
        status: 'evaluate',
      },
      {
        id: 'tool-calling',
        labelKey: 'infrastructure.domain.tools.toolCalling',
        status: 'evaluate',
      },
      {
        id: 'toolkits',
        labelKey: 'infrastructure.domain.tools.toolkits',
        status: 'evaluate',
      },
      {
        id: 'external-api-integrations',
        labelKey: 'infrastructure.domain.tools.externalApiIntegrations',
        status: 'evaluate',
      },
    ],
  },
  {
    id: 'agents',
    index: '06',
    icon: 'agent',
    titleKey: 'infrastructure.domain.agents.title',
    subtitleKey: 'infrastructure.domain.agents.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'agent-creation',
        labelKey: 'infrastructure.domain.agents.agentCreation',
        status: 'evaluate',
      },
      {
        id: 'tool-execution-loop',
        labelKey: 'infrastructure.domain.agents.toolExecutionLoop',
        status: 'evaluate',
      },
      {
        id: 'agent-state',
        labelKey: 'infrastructure.domain.agents.agentState',
        status: 'evaluate',
      },
      {
        id: 'middleware',
        labelKey: 'infrastructure.domain.agents.middleware',
        status: 'evaluate',
      },
    ],
  },
  {
    id: 'composition',
    index: '07',
    icon: 'compose',
    titleKey: 'infrastructure.domain.composition.title',
    subtitleKey: 'infrastructure.domain.composition.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'runnables',
        labelKey: 'infrastructure.domain.composition.runnables',
        status: 'evaluate',
      },
      {
        id: 'prompt-templates',
        labelKey: 'infrastructure.domain.composition.promptTemplates',
        status: 'evaluate',
      },
      {
        id: 'output-parsers',
        labelKey: 'infrastructure.domain.composition.outputParsers',
        status: 'evaluate',
      },
      {
        id: 'structured-output',
        labelKey: 'infrastructure.domain.composition.structuredOutput',
        status: 'evaluate',
      },
      {
        id: 'streaming-async',
        labelKey: 'infrastructure.domain.composition.streamingAsync',
        status: 'evaluate',
      },
    ],
  },
  {
    id: 'memory-context',
    index: '08',
    icon: 'memory',
    titleKey: 'infrastructure.domain.memoryContext.title',
    subtitleKey: 'infrastructure.domain.memoryContext.subtitle',
    status: 'evaluate',
    capabilities: [
      {
        id: 'message-history',
        labelKey: 'infrastructure.domain.memoryContext.messageHistory',
        status: 'evaluate',
      },
      {
        id: 'short-term-state',
        labelKey: 'infrastructure.domain.memoryContext.shortTermState',
        status: 'evaluate',
      },
      {
        id: 'long-term-memory-integrations',
        labelKey: 'infrastructure.domain.memoryContext.longTermMemoryIntegrations',
        status: 'evaluate',
      },
      {
        id: 'context-management',
        labelKey: 'infrastructure.domain.memoryContext.contextManagement',
        status: 'evaluate',
      },
    ],
  },
]

export const ECOSYSTEM_ENTRIES: EcosystemEntry[] = [
  {
    id: 'langchain',
    titleKey: 'infrastructure.ecosystem.langchain.title',
    kindKey: 'infrastructure.ecosystem.langchain.kind',
    summaryKey: 'infrastructure.ecosystem.langchain.summary',
    status: 'planned',
    docsUrl: 'https://python.langchain.com/',
  },
  {
    id: 'langfuse',
    titleKey: 'infrastructure.ecosystem.langfuse.title',
    kindKey: 'infrastructure.ecosystem.langfuse.kind',
    summaryKey: 'infrastructure.ecosystem.langfuse.summary',
    status: 'adopted',
    docsUrl: 'https://langfuse.com/docs',
  },
  {
    id: 'langgraph',
    titleKey: 'infrastructure.ecosystem.langgraph.title',
    kindKey: 'infrastructure.ecosystem.langgraph.kind',
    summaryKey: 'infrastructure.ecosystem.langgraph.summary',
    status: 'evaluate',
    docsUrl: 'https://langchain-ai.github.io/langgraph/',
  },
  {
    id: 'mcp-adapters',
    titleKey: 'infrastructure.ecosystem.mcpAdapters.title',
    kindKey: 'infrastructure.ecosystem.mcpAdapters.kind',
    summaryKey: 'infrastructure.ecosystem.mcpAdapters.summary',
    status: 'evaluate',
    docsUrl: 'https://modelcontextprotocol.io/',
  },
  {
    id: 'deployment',
    titleKey: 'infrastructure.ecosystem.deployment.title',
    kindKey: 'infrastructure.ecosystem.deployment.kind',
    summaryKey: 'infrastructure.ecosystem.deployment.summary',
    status: 'in-progress',
    docsUrl: 'https://docs.docker.com/compose/',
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
    domainIds: CAPABILITY_DOMAINS.map((domain) => domain.id),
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
  deployment: {
    id: 'deployment',
    titleKey: 'infrastructure.ecosystem.deployment.title',
    summaryKey: 'infrastructure.detail.deployment.summary',
    status: 'in-progress',
    docsUrl: 'https://docs.docker.com/compose/',
    noteKeys: ['infrastructure.detail.deployment.note'],
  },
}

export function getRegistryDetail(
  id: string | undefined,
): RegistryDetail | undefined {
  if (!id) return undefined
  return REGISTRY_DETAILS[id]
}

export function infrastructureDetailTitleKey(
  id: string | undefined,
): MessageKey {
  return getRegistryDetail(id)?.titleKey ?? 'nav.infrastructure'
}
