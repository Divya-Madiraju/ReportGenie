export interface User {
  id: number;
  org_id: number;
  team_id?: number | null;
  email: string;
  full_name: string;
  role: string;
  job_title: string;
  is_active: boolean;
  mfa_enabled: boolean;
  permissions: string[];
}

export interface ConnectorCatalogItem {
  source_type: string;
  display_name: string;
  category: string;
  description: string;
  config_fields: Array<{
    name: string;
    label: string;
    type: string;
    required?: boolean;
    default?: unknown;
  }>;
}

export interface DataSource {
  id: number;
  name: string;
  source_type: string;
  description: string;
  is_enabled: boolean;
  status: string;
  refresh_interval_minutes: number;
  failure_count: number;
  last_error: string;
  last_checked_at?: string;
  last_success_at?: string;
  config: Record<string, unknown>;
}

export interface Dataset {
  id: number;
  name: string;
  slug: string;
  category: string;
  description: string;
  row_count: number;
  column_count: number;
  current_version: number;
  quality_score: number;
  last_refreshed_at?: string;
  schema?: Array<{ name: string; type: string }>;
  versions?: Array<{ version: number; row_count: number; checksum: string; change_summary: string; created_at: string }>;
}

export interface ReportDefinition {
  id: number;
  dataset_id: number;
  name: string;
  report_type: string;
  industry: string;
  description: string;
  config: Record<string, unknown>;
  status: string;
  current_version: number;
  updated_at?: string;
}

export interface OverviewStats {
  data_sources: number;
  datasets: number;
  total_records: number;
  avg_quality_score: number;
  reports: number;
  generated_reports: number;
  active_schedules: number;
  open_anomalies: number;
  unread_insights: number;
}
