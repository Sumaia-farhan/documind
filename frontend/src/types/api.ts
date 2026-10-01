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
