export type Repository = {
  id: string;
  connection_id: string;
  full_name: string;
  clone_url: string;
  local_path: string;
  default_branch: string;
  language_summary: Record<string, unknown>;
  framework_summary: Record<string, unknown>;
  scan_status: string;
  summary: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
};

export type FileSummary = {
  id: string;
  repository_id: string;
  path: string;
  language: string;
  summary: string;
  symbols_json: Record<string, unknown>;
  created_at: string;
  updated_at: string;
};

export type ProjectSummary = {
  repository_id: string;
  repository_name: string;
  summary: string;
  language_summary: Record<string, unknown>;
  framework_summary: Record<string, unknown>;
  file_count: number;
  function_count: number;
  class_count: number;
  route_count: number;
};

export type ChatMessage = {
  role: 'user' | 'assistant';
  content: string;
};

export type SearchResult = {
  id: string;
  content: string;
  metadata: Record<string, unknown>;
  score: number;
};

export type FileContent = {
  path: string;
  language: string;
  content: string;
  size: number;
};

export type DeployCheck = {
  name: string;
  status: string;
  detail: string;
  fix_file: string | null;
};

export type Deployment = {
  repository_id: string;
  repository_name: string;
  project_type: string;
  port: number | null;
  url: string | null;
  status: string;
  checks: DeployCheck[];
  message: string;
};

export type DeployVerify = {
  repository_id: string;
  status: string;
  url: string | null;
  healthy: boolean;
  detail: string;
};

export type DeployFix = {
  repository_id: string;
  checks: DeployCheck[];
  applied_fixes: Array<{ path: string; check: string }>;
  deployment: Deployment | null;
  message: string;
};

export type FileFixResult = {
  path: string;
  suggested_content: string;
  explanation?: string;
  improvements?: string[];
  applied?: boolean;
};
