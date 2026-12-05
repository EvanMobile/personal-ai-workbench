import type { SVGProps } from 'react'
import type { LucideIcon } from 'lucide-react'
import {
  Activity,
  Archive,
  ArrowLeft,
  ArrowUpRight,
  Book,
  Bot,
  BrainCircuit,
  Check,
  ChevronDown,
  ChevronRight,
  Container,
  Database,
  Eye,
  File,
  FileInput,
  FileText,
  Folder,
  FolderOpen,
  Gauge,
  Image,
  Layers,
  LayoutGrid,
  Link,
  Maximize,
  MessageSquareText,
  MessagesSquare,
  Minimize,
  Moon,
  Network,
  PanelLeft,
  PanelRight,
  Pencil,
  Play,
  Plus,
  RefreshCw,
  Rocket,
  RotateCcw,
  Search,
  Send,
  Server,
  Sparkles,
  Square,
  Sun,
  Terminal,
  Trash2,
  TriangleAlert,
  Upload,
  Workflow,
  Wrench,
  X,
  Zap,
} from 'lucide-react'

/**
 * Single icon outlet for the application. Names stay stable across the UI so
 * callers never import icon libraries directly; the mapping is the only place
 * that knows which Lucide glyph backs a given name.
 */
export type IconName =
  | 'workbench'
  | 'terminal'
  | 'folder'
  | 'folder-open'
  | 'chevron-right'
  | 'chevron-down'
  | 'plus'
  | 'x'
  | 'file'
  | 'image'
  | 'layers'
  | 'grid'
  | 'book'
  | 'bolt'
  | 'chat'
  | 'send'
  | 'refresh'
  | 'archive'
  | 'edit'
  | 'arrow-left'
  | 'arrow-up-right'
  | 'maximize'
  | 'minimize'
  | 'panel-right'
  | 'panel-left'
  | 'alert'
  | 'check'
  | 'database'
  | 'page'
  | 'sparkles'
  | 'assistant'
  | 'network'
  | 'trash'
  | 'eye'
  | 'upload'
  | 'activity'
  | 'link'
  | 'sun'
  | 'moon'
  | 'documents'
  | 'model'
  | 'vector'
  | 'search'
  | 'retriever'
  | 'tool'
  | 'agent'
  | 'compose'
  | 'memory'
  | 'deployment'
  | 'langfuse'
  | 'container'
  | 'server'
  | 'play'
  | 'stop'
  | 'restart'

const ICONS: Record<IconName, LucideIcon> = {
  workbench: Workflow,
  terminal: Terminal,
  folder: Folder,
  'folder-open': FolderOpen,
  'chevron-right': ChevronRight,
  'chevron-down': ChevronDown,
  plus: Plus,
  x: X,
  file: File,
  image: Image,
  layers: Layers,
  grid: LayoutGrid,
  book: Book,
  bolt: Zap,
  chat: MessageSquareText,
  send: Send,
  refresh: RefreshCw,
  archive: Archive,
  edit: Pencil,
  'arrow-left': ArrowLeft,
  'arrow-up-right': ArrowUpRight,
  maximize: Maximize,
  minimize: Minimize,
  'panel-right': PanelRight,
  'panel-left': PanelLeft,
  alert: TriangleAlert,
  check: Check,
  database: Database,
  page: FileText,
  sparkles: Sparkles,
  assistant: Bot,
  network: Network,
  trash: Trash2,
  eye: Eye,
  upload: Upload,
  activity: Activity,
  link: Link,
  sun: Sun,
  moon: Moon,
  documents: FileInput,
  model: BrainCircuit,
  vector: Database,
  search: Search,
  retriever: Search,
  tool: Wrench,
  agent: Bot,
  compose: Workflow,
  memory: MessagesSquare,
  deployment: Rocket,
  langfuse: Gauge,
  container: Container,
  server: Server,
  play: Play,
  stop: Square,
  restart: RotateCcw,
}

interface IconProps extends SVGProps<SVGSVGElement> {
  name: IconName
  size?: number
}

export function Icon({
  name,
  size = 14,
  strokeWidth = 1.6,
  className,
  ...rest
}: IconProps) {
  const Glyph = ICONS[name]
  return (
    <Glyph
      size={size}
      strokeWidth={strokeWidth}
      className={className}
      aria-hidden="true"
      focusable="false"
      {...rest}
    />
  )
}
