'use client';

import React, { useEffect, useState } from 'react';
import {
  Box,
  Paper,
  Grid,
  TextField,
  InputAdornment,
  Select,
  MenuItem,
  FormControl,
  InputLabel,
  Chip,
  Typography,
  CircularProgress,
  Pagination,
  SelectChangeEvent,
  Button,
} from '@mui/material';
import { Search, FilterList, Download } from '@mui/icons-material';
import InsightCard from './InsightCard';
import { insightsService } from '@/lib/api/services';
import { Insight } from '@/lib/api/types';
import { useStore } from '@/lib/store/useStore';

interface InsightListProps {
  runId?: string;
}

export default function InsightList({ runId }: InsightListProps) {
  const { insights, setInsights, insightLoading, setInsightLoading, setNotification } = useStore();
  const [page, setPage] = useState(1);
  const [totalPages, setTotalPages] = useState(1);
  const [searchQuery, setSearchQuery] = useState('');
  const [filterType, setFilterType] = useState('all');
  const [sortBy, setSortBy] = useState('confidence');
  const [filteredInsights, setFilteredInsights] = useState<Insight[]>([]);

  const fetchInsights = async () => {
    setInsightLoading(true);
    try {
      const response = await insightsService.list(runId, page, 50);
      setInsights(response.items);
      setTotalPages(response.pages);
      setFilteredInsights(response.items);
    } catch (error: any) {
      setNotification({
        message: 'Failed to fetch insights',
        type: 'error',
      });
    } finally {
      setInsightLoading(false);
    }
  };

  useEffect(() => {
    fetchInsights();
  }, [runId, page]);

  useEffect(() => {
    // Apply filters and search
    let filtered = [...insights];
    
    // Search filter
    if (searchQuery) {
      filtered = filtered.filter((insight) =>
        insight.content.toLowerCase().includes(searchQuery.toLowerCase())
      );
    }
    
    // Type filter
    if (filterType !== 'all') {
      filtered = filtered.filter((insight) => insight.insight_type === filterType);
    }
    
    // Sort
    filtered.sort((a, b) => {
      switch (sortBy) {
        case 'confidence':
          return b.confidence_score - a.confidence_score;
        case 'importance':
          return b.importance_score - a.importance_score;
        case 'recent':
          return new Date(b.created_at).getTime() - new Date(a.created_at).getTime();
        default:
          return 0;
      }
    });
    
    setFilteredInsights(filtered);
  }, [insights, searchQuery, filterType, sortBy]);

  const handleExport = () => {
    const dataStr = JSON.stringify(filteredInsights, null, 2);
    const dataUri = 'data:application/json;charset=utf-8,'+ encodeURIComponent(dataStr);
    
    const exportFileDefaultName = `insights_${runId || 'all'}_${new Date().toISOString()}.json`;
    
    const linkElement = document.createElement('a');
    linkElement.setAttribute('href', dataUri);
    linkElement.setAttribute('download', exportFileDefaultName);
    linkElement.click();
  };

  const insightTypes = Array.from(
    new Set(insights.map((i) => i.insight_type))
  );

  if (insightLoading && insights.length === 0) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box>
      <Paper sx={{ p: 2, mb: 3 }}>
        <Grid container spacing={2} alignItems="center">
          <Grid item xs={12} md={4}>
            <TextField
              fullWidth
              size="small"
              placeholder="Search insights..."
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              InputProps={{
                startAdornment: (
                  <InputAdornment position="start">
                    <Search />
                  </InputAdornment>
                ),
              }}
            />
          </Grid>
          
          <Grid item xs={12} md={3}>
            <FormControl fullWidth size="small">
              <InputLabel>Type</InputLabel>
              <Select
                value={filterType}
                label="Type"
                onChange={(e: SelectChangeEvent) => setFilterType(e.target.value)}
              >
                <MenuItem value="all">All Types</MenuItem>
                {insightTypes.map((type) => (
                  <MenuItem key={type} value={type}>
                    {type}
                  </MenuItem>
                ))}
              </Select>
            </FormControl>
          </Grid>
          
          <Grid item xs={12} md={3}>
            <FormControl fullWidth size="small">
              <InputLabel>Sort By</InputLabel>
              <Select
                value={sortBy}
                label="Sort By"
                onChange={(e: SelectChangeEvent) => setSortBy(e.target.value)}
              >
                <MenuItem value="confidence">Confidence</MenuItem>
                <MenuItem value="importance">Importance</MenuItem>
                <MenuItem value="recent">Most Recent</MenuItem>
              </Select>
            </FormControl>
          </Grid>
          
          <Grid item xs={12} md={2}>
            <Button
              fullWidth
              variant="outlined"
              startIcon={<Download />}
              onClick={handleExport}
            >
              Export
            </Button>
          </Grid>
        </Grid>
        
        <Box sx={{ mt: 2, display: 'flex', alignItems: 'center', gap: 1 }}>
          <FilterList fontSize="small" />
          <Typography variant="body2" color="text.secondary">
            {filteredInsights.length} insights
          </Typography>
          {searchQuery && (
            <Chip
              label={`Search: ${searchQuery}`}
              size="small"
              onDelete={() => setSearchQuery('')}
            />
          )}
          {filterType !== 'all' && (
            <Chip
              label={`Type: ${filterType}`}
              size="small"
              onDelete={() => setFilterType('all')}
            />
          )}
        </Box>
      </Paper>
      
      <Grid container spacing={2}>
        {filteredInsights.map((insight) => (
          <Grid item xs={12} key={insight.id}>
            <InsightCard insight={insight} />
          </Grid>
        ))}
      </Grid>
      
      {filteredInsights.length === 0 && !insightLoading && (
        <Paper sx={{ p: 4, textAlign: 'center' }}>
          <Typography variant="h6" color="text.secondary">
            No insights found
          </Typography>
          <Typography variant="body2" color="text.secondary">
            {searchQuery || filterType !== 'all'
              ? 'Try adjusting your filters'
              : 'Run an analysis to generate insights'}
          </Typography>
        </Paper>
      )}
      
      {totalPages > 1 && (
        <Box sx={{ mt: 3, display: 'flex', justifyContent: 'center' }}>
          <Pagination
            count={totalPages}
            page={page}
            onChange={(_, value) => setPage(value)}
            color="primary"
          />
        </Box>
      )}
    </Box>
  );
}