export type ApiResponse<T> = {
  data: T;
  requestId: string;
  meta?: { page: number; limit: number; total: number };
};

export type User = {
  id: string;
  email: string;
  fullName: string;
  status: "active" | "disabled";
  createdAt: string;
};

export type WorkspaceRole = "owner" | "editor" | "viewer";

export type Workspace = {
  id: string;
  name: string;
  role: WorkspaceRole;
  aiEnabled: boolean;
  dailyAiLimit: number;
  memberCount: number;
  createdAt: string;
};

export type Me = User & { workspaces: Workspace[] };

export type FileType = "pdf" | "docx" | "txt";
export type DocumentStatus = "uploaded" | "parsing" | "indexing" | "ready" | "failed";

export type DocumentItem = {
  id: string;
  title: string;
  folderId: string | null;
  tags: string[];
  visibility: "workspace" | "restricted";
  createdBy: string;
  fileType: FileType;
  status: DocumentStatus;
  activeRevisionId: string | null;
  pendingRevisionId: string | null;
  revisionCounter: number;
  canEdit: boolean;
  canManagePermissions: boolean;
  createdAt: string;
  updatedAt: string;
};

export type Revision = {
  id: string;
  documentId: string;
  revisionNo: number;
  originalName: string;
  mimeType: string;
  sizeBytes: number;
  status: DocumentStatus;
  chunkCount: number | null;
  errorCode: string | null;
  embeddingModel: string | null;
  createdAt: string;
};

export type DocumentDetail = DocumentItem & { activeRevision: Revision | null; pendingRevision: Revision | null };

export type Folder = { id: string; name: string; parentId: string | null; createdAt: string };

export type Collection = { id: string; name: string; documentIds: string[]; documentCount: number; createdAt: string };

export type Member = { userId: string; role: WorkspaceRole; email: string; fullName: string };

export type ActivityItem = { id: string; action: string; entityType: string; createdAt: string };

export type Dashboard = {
  documentCount: number;
  statusCounts: Partial<Record<DocumentStatus, number>>;
  recentDocuments: DocumentItem[];
  recentActivity: ActivityItem[];
};

export type Locator = { kind: "page" | "paragraph" | "line"; start: number; end: number };

export type Chunk = { id: string; ordinal: number; text: string; heading: string | null; locator: Locator; tokenCount: number };

export type SearchMode = "keyword" | "semantic" | "hybrid";

export type SearchResult = {
  chunkId: string;
  documentId: string;
  revisionId: string;
  title: string;
  excerpt: string;
  heading: string | null;
  locator: Locator;
  ordinal: number;
  score: number;
};

export type Citation = {
  label: string;
  documentId: string;
  revisionId: string;
  chunkId: string;
  locator: Locator;
  title: string;
  excerpt: string;
};

export type ChatAnswer = {
  messageId: string;
  answer: string;
  citations: Citation[];
  retrievalMode: SearchMode | null;
  insufficientEvidence: boolean;
};

export type Conversation = {
  id: string;
  title: string;
  scope: { documentIds?: string[]; collectionId?: string };
  updatedAt: string;
};

export type Message = {
  id: string;
  role: "user" | "assistant";
  text: string;
  citations: Omit<Citation, "title" | "excerpt">[];
  redacted: boolean;
  insufficientEvidence: boolean;
  createdAt: string;
};

export type DocumentPermissions = {
  visibility: "workspace" | "restricted";
  grants: { userId: string; permission: "read" | "edit"; email: string; fullName: string }[];
};

export type ArtifactType = "summary" | "comparison" | "extraction";
export type ExtractionPreset = "contacts" | "key_dates" | "action_items";

export type Coverage = { complete: boolean; processedChunks: number; totalChunks: number; processedRange: Locator | null };

export type CitedText = { text: string; citations: string[] };

export type SummaryOutput = { overview: string; keyPoints: CitedText[]; coverage: Coverage; label: string };
export type ComparisonOutput = {
  overview: string;
  topics: { topic: string; relation: "agree" | "differ" | "only_left" | "only_right"; left: CitedText | null; right: CitedText | null }[];
  coverage: { left: Coverage; right: Coverage };
};
export type ExtractionOutput = { preset: ExtractionPreset; items: (Record<string, string | null> & { evidence: string[] })[]; coverage: Coverage };

export type ArtifactSummary = {
  id: string;
  type: ArtifactType;
  title: string;
  state: "pending" | "ready" | "failed";
  errorCode: string | null;
  outdated: boolean;
  createdAt: string;
};

export type Artifact = ArtifactSummary & {
  output: SummaryOutput | ComparisonOutput | ExtractionOutput | null;
  citations: Citation[];
  model: string | null;
};

export type Usage = {
  dailyLimit: number;
  today: number;
  requestsByDay: { day: string; requests: number }[];
  runs: { day: string; agent: string; runs: number; tokensIn: number; tokensOut: number; cost: number; failed: number }[];
};
