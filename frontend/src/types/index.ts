export type Role = "admin" | "editor" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export type StorageType = "local" | "smb";

export interface Cabinet {
  id: string;
  name: string;
  description: string | null;
  storage_type: StorageType;
  smb_server: string | null;
  smb_share: string | null;
  smb_path: string | null;
  smb_domain: string | null;
  smb_username: string | null;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export interface CabinetAccessEntry {
  user_id: string;
  email: string;
  full_name: string;
  role: Role;
  granted_at: string;
  granted_by: string;
}

export interface CabinetFile {
  id: string;
  cabinet_id: string;
  title: string;
  description: string | null;
  tags: string[];
  custom_field_values: Record<string, string>;
  created_by: string;
  created_at: string;
  updated_at: string;
}

export type CustomFieldType = "text" | "number" | "date" | "dropdown";

export interface CustomField {
  id: string;
  cabinet_id: string;
  label: string;
  field_type: CustomFieldType;
  options: string[];
  position: number;
  created_at: string;
}

export interface Section {
  id: string;
  file_id: string;
  title: string;
  position: number;
  created_at: string;
}

export interface CabinetFileDetail extends CabinetFile {
  sections: Section[];
}

export type ScanStatus = "pending" | "processing" | "complete" | "failed";

export interface DocumentSummary {
  id: string;
  section_id: string;
  original_filename: string;
  mime_type: string;
  size_bytes: number;
  uploaded_by: string;
  uploaded_at: string;
  scan_status: ScanStatus;
  scan_error: string | null;
  ai_tags: string[];
}

export interface DocumentDetail extends DocumentSummary {
  extracted_text: string | null;
  ai_summary: string | null;
  document_type: string | null;
  key_entities: string[];
}

export interface SearchResult {
  document_id: string;
  section_id: string;
  file_id: string;
  file_title: string;
  section_title: string;
  original_filename: string;
  ai_tags: string[];
  scan_status: ScanStatus;
  similarity: number;
  snippet: string | null;
  summary: string | null;
  document_type: string | null;
  key_entities: string[];
}

export interface SetupStatus {
  needs_setup: boolean;
  ai_scan_configured: boolean;
  semantic_search_configured: boolean;
}

export interface AiConfigStatus {
  anthropic_configured: boolean;
  voyage_configured: boolean;
}

export interface FileTemplate {
  id: string;
  name: string;
  description: string | null;
  section_titles: string[];
  created_by: string;
  created_at: string;
}

export interface UpdateCheck {
  current: string;
  checked: boolean;
  latest: string | null;
  update_available: boolean | null;
  url: string | null;
  reason: string | null;
}

// Free-form: written by different processes (the API, the CLI inside the
// container, and update-daemon.sh on the host) at different stages, so
// fields beyond `status` are all optional and best-effort.
export interface UpdateStatus {
  status: "idle" | "queued" | "backing_up" | "backed_up" | "updating" | "success" | "failed" | string;
  updated_at?: string;
  requested_at?: string;
  requested_by?: string;
  current_version?: string;
  from_version?: string;
  to_version?: string;
  backup_path?: string;
  backup_container_path?: string;
  error?: string;
  note?: string;
}
