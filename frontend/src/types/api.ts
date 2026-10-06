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
