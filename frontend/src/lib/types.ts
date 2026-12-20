export type ProcessingMode = "local_only" | "redacted_cloud" | "direct_cloud";

export interface PlaybookRule {
  clause_key: string;
  label: string;
  rule_type: "max_number" | "min_number" | "require_true";
  threshold?: number | null;
  warn_threshold?: number | null;
  severity_on_fail: "BLOCKER" | "WARN";
  redline_template: string;
}

export interface Playbook {
  id: string;
  name: string;
  description: string;
  jurisdiction: string;
  rules: PlaybookRule[];
  is_builtin: boolean;
  created_at: string;
  updated_at: string;
}

export interface ClauseFinding {
  clause_key: string;
  label: string;
  status: "PASS" | "WARN" | "BLOCKER" | "MISSING";
  extracted_value: string | number | boolean | null;
  threshold_display: string;
  page: number | null;
  quote: string;
  explanation: string;
  redline: string;
}

export interface AnalysisResult {
  engine: string;
  vendor_name: string | null;
  effective_date: string | null;
  initial_term_months: number | null;
  last_safe_cancel_date: string | null;
  executive_summary: string;
  risk_score: number;
  blocker_count: number;
  warn_count: number;
  pass_count: number;
  findings: ClauseFinding[];
  negotiation_email: string;
  prompt_injection_signals: string[];
}

export interface ReviewResponse {
  review_id: string;
  filename: string;
  sha256: string;
  page_count: number;
  mode: ProcessingMode;
  ephemeral_zero_retention: boolean;
  vault_item_id: string | null;
  playbook: { id: string; name: string; jurisdiction: string };
  redaction_summary: {
    total: number;
    counts: Record<string, number>;
    applied_before_cloud: boolean;
  };
  analysis: AnalysisResult;
  analysis_v2: AnalysisResult | null;
  diff: {
    v1_risk_score: number;
    v2_risk_score: number;
    delta_risk_score: number;
    resolved_issues: string[];
    new_issues: string[];
    unified_diff: string[];
  } | null;
}

export interface RedactPreviewResponse {
  filename: string;
  kind: string;
  sha256: string;
  page_count: number;
  word_count: number;
  total_redactions: number;
  redaction_counts: Record<string, number>;
  masked_preview: string;
  truncated: boolean;
}

export interface AuditEvent {
  id: number;
  timestamp: string;
  action: string;
  mode: string;
  file_sha256: string;
  details: Record<string, unknown>;
  prev_hash: string;
  entry_hash: string;
}

export interface VaultItem {
  id: string;
  filename: string;
  sha256: string;
  size_bytes: number;
  mime_type: string;
  encrypted: boolean;
  created_at: string;
}

export interface HealthInfo {
  status: string;
  python: string;
  pymupdf: boolean;
  python_docx: boolean;
  reportlab: boolean;
  pillow: boolean;
  cryptography: boolean;
  google_genai: boolean;
  gemini_configured: boolean;
  gemini_model: string;
  vault_encryption: string;
  vault_key_persistent: boolean;
  ephemeral_default: boolean;
  max_upload_mb: number;
  max_pdf_pages: number;
  storage_dir: string;
}
