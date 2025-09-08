import { create } from 'zustand';
import { Run, Insight, Source } from '@/lib/api/types';

interface AppState {
  // Runs
  runs: Run[];
  currentRun: Run | null;
  runLoading: boolean;
  setRuns: (runs: Run[]) => void;
  setCurrentRun: (run: Run | null) => void;
  setRunLoading: (loading: boolean) => void;
  updateRun: (runId: string, updates: Partial<Run>) => void;
  
  // Insights
  insights: Insight[];
  insightLoading: boolean;
  setInsights: (insights: Insight[]) => void;
  setInsightLoading: (loading: boolean) => void;
  
  // Sources
  sources: Source[];
  sourceLoading: boolean;
  setSources: (sources: Source[]) => void;
  setSourceLoading: (loading: boolean) => void;
  
  // UI State
  sidebarOpen: boolean;
  setSidebarOpen: (open: boolean) => void;
  notification: { message: string; type: 'success' | 'error' | 'info' } | null;
  setNotification: (notification: { message: string; type: 'success' | 'error' | 'info' } | null) => void;
}

export const useStore = create<AppState>((set) => ({
  // Runs
  runs: [],
  currentRun: null,
  runLoading: false,
  setRuns: (runs) => set({ runs }),
  setCurrentRun: (run) => set({ currentRun: run }),
  setRunLoading: (loading) => set({ runLoading: loading }),
  updateRun: (runId, updates) =>
    set((state) => ({
      runs: state.runs.map((r) =>
        r.run_id === runId ? { ...r, ...updates } : r
      ),
      currentRun:
        state.currentRun?.run_id === runId
          ? { ...state.currentRun, ...updates }
          : state.currentRun,
    })),
  
  // Insights
  insights: [],
  insightLoading: false,
  setInsights: (insights) => set({ insights }),
  setInsightLoading: (loading) => set({ insightLoading: loading }),
  
  // Sources
  sources: [],
  sourceLoading: false,
  setSources: (sources) => set({ sources }),
  setSourceLoading: (loading) => set({ sourceLoading: loading }),
  
  // UI State
  sidebarOpen: true,
  setSidebarOpen: (open) => set({ sidebarOpen: open }),
  notification: null,
  setNotification: (notification) => set({ notification }),
}));