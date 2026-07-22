export type Role = "admin" | "editor" | "viewer";

export interface User {
  id: string;
  email: string;
  full_name: string;
  role: Role;
  is_active: boolean;
}

export interface CabinetFile {
  id: string;
  title: string;
  description: string | null;
  tags: string[];
  created_by: string;
  created_at: string;
  updated_at: string;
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
