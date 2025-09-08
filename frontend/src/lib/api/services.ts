import apiClient from './client';
import {
  HealthResponse,
  Source,
  Run,
  RunStatus,
  Insight,
  InsightListResponse,
  RunListResponse,
  CreateRunRequest,
  UploadSourceRequest,
  SourceResultItem,
  SourceResultDetail,
} from './types';

// Health Service
export const healthService = {
  check: async (): Promise<HealthResponse> => {
    const response = await apiClient.get<HealthResponse>('/health');
    return response.data;
  },
};

// Sources Service
export const sourcesService = {
  list: async (): Promise<Source[]> => {
    const response = await apiClient.get<Source[]>('/sources');
    return response.data;
  },
  listResults: async (params?: { run_id?: string; page?: number; size?: number; search?: string }): Promise<SourceResultItem[]> => {
    const response = await apiClient.get<SourceResultItem[]>('/sources/results/list', { params });
    return response.data;
  },
  getResult: async (id: string): Promise<SourceResultDetail> => {
    const response = await apiClient.get<SourceResultDetail>(`/sources/results/${id}`);
    return response.data;
  },
  get: async (id: string): Promise<Source> => {
    const response = await apiClient.get<Source>(`/sources/${id}`);
    return response.data;
  },
  
  upload: async (request: UploadSourceRequest): Promise<Source> => {
    const formData = new FormData();
    formData.append('file', request.file);
    if (request.description) {
      formData.append('description', request.description);
    }
    if (request.metadata) {
      formData.append('metadata', JSON.stringify(request.metadata));
    }
    
    const response = await apiClient.post<Source>('/sources/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
    });
    return response.data;
  },
  
  delete: async (id: string): Promise<void> => {
    await apiClient.delete(`/sources/${id}`);
  },
};

// Runs Service
export const runsService = {
  create: async (request: CreateRunRequest): Promise<Run> => {
    const response = await apiClient.post<Run>('/runs', request);
    return response.data;
  },
  
  list: async (page = 1, limit = 20): Promise<RunListResponse> => {
    const response = await apiClient.get<RunListResponse>('/runs', {
      params: { page, limit },
    });
    return response.data;
  },
  
  get: async (id: string): Promise<Run> => {
    const response = await apiClient.get<Run>(`/runs/${id}`);
    return response.data;
  },
  
  getStatus: async (id: string): Promise<RunStatus> => {
    const response = await apiClient.get<RunStatus>(`/runs/${id}/status`);
    return response.data;
  },
  
  cancel: async (id: string): Promise<void> => {
    await apiClient.delete(`/runs/${id}`);
  },
};

// Insights Service
export const insightsService = {
  list: async (
    runId?: string,
    page = 1,
    size = 50
  ): Promise<InsightListResponse> => {
    const params: any = { page, size };
    if (runId) {
      params.run_id = runId;
    }
    
    const response = await apiClient.get<InsightListResponse>('/insights', {
      params,
    });
    return response.data;
  },
  
  get: async (id: string): Promise<Insight> => {
    const response = await apiClient.get<Insight>(`/insights/${id}`);
    return response.data;
  },
  
  search: async (query: string, runIds?: string[]): Promise<Insight[]> => {
    const response = await apiClient.post<Insight[]>('/insights/search', {
      query,
      run_ids: runIds,
      use_semantic: true,
      limit: 50,
    });
    return response.data;
  },
};