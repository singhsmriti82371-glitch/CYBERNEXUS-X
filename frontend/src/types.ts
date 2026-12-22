export type Role = 'Analyst' | 'Senior Investigator' | 'Approving Officer' | 'Auditor';

export interface Indicator {
  id: string;
  type: string;
  value: string;
  defanged_value?: string;
  access_basis?: string;
  snippet?: string;
  source_field?: string;
}

export interface Complaint {
  id: string;
  complaint_date: string;
  state_district: string;
  reported_category: string;
  claimed_loss: number;
  crime_additional_info: string;
  suspect_details: string;
  ai_summary: string;
  ai_fraud_type: string;
  ai_confidence: number;
  cluster_id: string;
  access_basis: string;
  source_file: string;
  ingested_at: string;
  indicators: Indicator[];
}

export interface TriggeredFlag {
  id: string;
  group?: string;
  name: string;
  weight: number;
  reason: string;
}

export interface Website {
  id: string;
  complaint_ids: string[];
  url: string;
  final_url: string;
  domain: string;
  domain_status: string;
  access_status: string;
  http_status: number;
  redirect_chain: { hop: number; url: string; status: number }[];
  page_title: string;
  visible_text: string;
  html_metadata: Record<string, any>;
  page_elements: Record<string, boolean>;
  domain_intel: Record<string, any>;
  blacklist_status: string;
  blacklist_source: string;
  enrichment_mode: string;
  lookalike: Record<string, any>;
  payment_modes: string[];
  payment_details: Record<string, any>;
  payment_risk: {
    payment_modes: string[];
    payment_gateway_status: string;
    payment_gateway_name: string;
    gateway_domain: string;
    beneficiary_info: string;
    anonymous_payment_indicator: string;
    suspicious_payment_indicator: string;
    illegal_gateway_indicator: string;
    num_red_flags: number;
    num_applicable_criteria: number;
    weighted_score: number;
    payment_risk_percentage: number;
    risk_level: string;
    triggered_flags: TriggeredFlag[];
  };
  website_risk: {
    num_red_flags: number;
    num_applicable_criteria: number;
    skipped_offline_criteria: string[];
    weighted_risk_score: number;
    red_flag_percentage: number;
    risk_level: string;
    group_breakdown: Record<string, { triggered: number; applicable: number; weight: number }>;
    triggered_flags: TriggeredFlag[];
    rule_version_hash: string;
  };
  ai_website_type: string;
  ai_fraud_type: string;
  ai_confidence: number;
  ai_rationale: string;
  verified_website_type?: string;
  verified_fraud_type?: string;
  human_verification: string;
  confirmed_red_flags: string[];
  reviewer_remarks: string;
  verified_by?: string;
  verified_at?: string;
  action_recommended: string;
  screenshot_evidence_id?: string;
  qr_evidence_id?: string;
  captured_at: string;
  cluster_id?: string;
}

export interface SocialProfile {
  id: string;
  platform: string;
  handle: string;
  profile_url: string;
  display_name: string;
  bio_public: string;
  linked_urls: string[];
  access_basis: string;
  availability_status: string;
  complaint_ids: string[];
  cluster_id?: string;
  notes: string;
  first_seen: string;
}

export interface GraphNode {
  id: string;
  label: string;
  type: string;
  risk_level?: string;
  blacklist_status?: string;
  cluster_id?: string;
}

export interface GraphEdge {
  id: string;
  source: string;
  target: string;
  source_label: string;
  target_label: string;
  relationship_type: string;
  access_basis: string;
  confidence: number;
  why_related: string;
  evidence_refs: { id: string; type: string }[];
  limitations: string;
  verification_status: string;
  attribution_asserted: boolean;
  officer_remarks: string;
  verified_by?: string;
  verified_at?: string;
}

export interface EvidenceArtifact {
  id: string;
  artifact_type: string;
  title: string;
  case_ref: string;
  related_website_id?: string;
  related_indicator: string;
  access_basis: string;
  source_method: string;
  mime_type: string;
  file_size: number;
  sha256_hash: string;
  perceptual_hash: string;
  metadata: Record<string, any>;
  captured_by: string;
  captured_at: string;
  is_tampered_demo: number;
  last_integrity_status: string;
  last_verified_at: string;
  download_url: string;
}

export interface DraftNotice {
  id: string;
  reference_number: string;
  website_id: string;
  domain: string;
  intermediary_type: string;
  intermediary_name: string;
  intermediary_email: string;
  verified_category: string;
  notice_status: string;
  rule_version_hash: string;
  evidence_hashes: { id: string; artifact_type: string; sha256_hash: string }[];
  notice_text: string;
  created_by: string;
  approved_by?: string;
  remarks: string;
  created_at: string;
  updated_at: string;
}

export interface Rule {
  id: string;
  rule_group: string;
  name: string;
  description: string;
  weight: number;
  keywords: string[];
  enabled: boolean;
  is_builtin: boolean;
  updated_at: string;
}

export interface AuditLog {
  id: number;
  actor: string;
  role: string;
  action: string;
  target_id: string;
  details: string;
  timestamp_utc: string;
}
