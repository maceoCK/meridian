// API Response Types

export interface HealthResponse {
  status: string;
  version: string;
  timestamp: string;
  database: string;
  vector_store: string;
  dependencies: {
    llm_api: string;
    redis: string;
    search_api: string;
  };
}

export interface Source {
  id: string;
  name: string;
  description: string | null;
  source_type: string;
  file_size: number;
  created_at: string;
  updated_at: string;
  metadata: Record<string, any>;
}

export interface RunOptions {
  extract_entities: boolean;
  cluster_insights: boolean;
  merge_similar: boolean;
  calculate_confidence: boolean;
  max_sources: number;
  confidence_threshold: number;
  similarity_threshold: number;
}

export interface Run {
  run_id: string;
  status: 'queued' | 'processing' | 'completed' | 'failed' | 'cancelled';
  created_at: string;
  updated_at: string;
  completed_at: string | null;
  prompt: string;
  search_query: string;
  options: RunOptions;
  metadata: Record<string, any>;
  error: string | null;
}

export interface RunStage {
  stage: string;
  status: string;
  progress: number;
  message: string;
  started_at: string;
  completed_at: string | null;
}

export interface RunStatus {
  run_id: string;
  status: string;
  progress: number;
  stages: RunStage[];
  insights_count: number;
  sources_count: number;
  error: string | null;
  created_at: string;
  updated_at: string;
}

export interface Insight {
  id: string;
  run_id: string;
  source_id?: string;
  prompt_id?: string;
  insight_type: string;
  title: string;
  content: string;
  confidence_score: number;
  metadata: Record<string, any>;
  entities: any[];
  is_validated: boolean;
  validation_notes?: string;
  similarity_score?: number;
  created_at: string;
  updated_at: string;
  importance_score?: number;
  extra_metadata?: {
    entities?: string[];
    evidence_count?: number;
    tags?: string[];
  };
}

export interface InsightListResponse {
  items: Insight[];
  total: number;
  page: number;
  size: number;
  pages: number;
}

export interface RunListResponse {
  runs: Run[];
  total: number;
  page: number;
  pages: number;
}

export interface CreateRunRequest {
  prompt: string;
  search_query?: string;
  options?: Partial<RunOptions>;
  metadata?: Record<string, any>;
}

export interface UploadSourceRequest {
  file: File;
  description?: string;
  metadata?: Record<string, any>;
}

export interface SourceResultItem {
  id: string;
  run_id: string;
  source_type: string;
  source_name: string;
  url?: string | null;
  query?: string | null;
  word_count?: number | null;
  content_preview: string;
  created_at: string;
}

export interface SourceResultDetail {
  id: string;
  run_id: string;
  source_type: string;
  source_name: string;
  url?: string | null;
  query?: string | null;
  word_count?: number | null;
  content: string;
  created_at: string;
}