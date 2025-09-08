'use client';

import React, { useState } from 'react';
import {
  Paper,
  TextField,
  Button,
  Box,
  Typography,
  Switch,
  FormControlLabel,
  Slider,
  Grid,
  CircularProgress,
  Alert,
} from '@mui/material';
import { PlayArrow } from '@mui/icons-material';
import { runsService } from '@/lib/api/services';
import { CreateRunRequest } from '@/lib/api/types';
import { useStore } from '@/lib/store/useStore';
import { useRouter } from 'next/navigation';

export default function CreateRunForm() {
  const router = useRouter();
  const { setNotification } = useStore();
  const [loading, setLoading] = useState(false);
  const [formData, setFormData] = useState<CreateRunRequest>({
    prompt: '',
    search_query: '',
    options: {
      extract_entities: true,
      cluster_insights: true,
      merge_similar: true,
      calculate_confidence: true,
      max_sources: 5,
      confidence_threshold: 0.3,
      similarity_threshold: 0.75,
    },
    metadata: {},
  });

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    
    if (!formData.prompt.trim()) {
      setNotification({
        message: 'Please enter a prompt',
        type: 'error',
      });
      return;
    }

    setLoading(true);
    try {
      const run = await runsService.create(formData);
      setNotification({
        message: 'Run created successfully!',
        type: 'success',
      });
      router.push(`/runs/${run.run_id}`);
    } catch (error: any) {
      setNotification({
        message: error.response?.data?.detail || 'Failed to create run',
        type: 'error',
      });
    } finally {
      setLoading(false);
    }
  };

  const handleChange = (field: string, value: any) => {
    if (field.startsWith('options.')) {
      const optionField = field.replace('options.', '');
      setFormData({
        ...formData,
        options: {
          ...formData.options,
          [optionField]: value,
        },
      });
    } else {
      setFormData({
        ...formData,
        [field]: value,
      });
    }
  };

  return (
    <Paper sx={{ p: 3 }}>
      <Typography variant="h5" gutterBottom>
        Create New Analysis Run
      </Typography>
      
      <Box component="form" onSubmit={handleSubmit} sx={{ mt: 3 }}>
        <Grid container spacing={3}>
          <Grid item xs={12}>
            <TextField
              fullWidth
              label="Analysis Prompt"
              placeholder="What would you like to analyze?"
              multiline
              rows={3}
              value={formData.prompt}
              onChange={(e) => handleChange('prompt', e.target.value)}
              required
            />
          </Grid>
          
          <Grid item xs={12}>
            <TextField
              fullWidth
              label="Search Query (Optional)"
              placeholder="Custom search query (uses prompt if empty)"
              value={formData.search_query}
              onChange={(e) => handleChange('search_query', e.target.value)}
            />
          </Grid>
          
          <Grid item xs={12}>
            <Typography variant="h6" gutterBottom>
              Analysis Options
            </Typography>
          </Grid>
          
          <Grid item xs={12} md={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={formData.options?.extract_entities}
                  onChange={(e) =>
                    handleChange('options.extract_entities', e.target.checked)
                  }
                />
              }
              label="Extract Entities"
            />
          </Grid>
          
          <Grid item xs={12} md={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={formData.options?.cluster_insights}
                  onChange={(e) =>
                    handleChange('options.cluster_insights', e.target.checked)
                  }
                />
              }
              label="Cluster Insights"
            />
          </Grid>
          
          <Grid item xs={12} md={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={formData.options?.merge_similar}
                  onChange={(e) =>
                    handleChange('options.merge_similar', e.target.checked)
                  }
                />
              }
              label="Merge Similar Insights"
            />
          </Grid>
          
          <Grid item xs={12} md={6}>
            <FormControlLabel
              control={
                <Switch
                  checked={formData.options?.calculate_confidence}
                  onChange={(e) =>
                    handleChange('options.calculate_confidence', e.target.checked)
                  }
                />
              }
              label="Calculate Confidence"
            />
          </Grid>
          
          <Grid item xs={12} md={4}>
            <Typography gutterBottom>
              Max Sources: {formData.options?.max_sources}
            </Typography>
            <Slider
              value={formData.options?.max_sources || 5}
              onChange={(_, value) =>
                handleChange('options.max_sources', value)
              }
              min={1}
              max={20}
              marks
              valueLabelDisplay="auto"
            />
          </Grid>
          
          <Grid item xs={12} md={4}>
            <Typography gutterBottom>
              Confidence Threshold: {formData.options?.confidence_threshold}
            </Typography>
            <Slider
              value={formData.options?.confidence_threshold || 0.3}
              onChange={(_, value) =>
                handleChange('options.confidence_threshold', value)
              }
              min={0}
              max={1}
              step={0.1}
              marks
              valueLabelDisplay="auto"
            />
          </Grid>
          
          <Grid item xs={12} md={4}>
            <Typography gutterBottom>
              Similarity Threshold: {formData.options?.similarity_threshold}
            </Typography>
            <Slider
              value={formData.options?.similarity_threshold || 0.75}
              onChange={(_, value) =>
                handleChange('options.similarity_threshold', value)
              }
              min={0}
              max={1}
              step={0.05}
              marks
              valueLabelDisplay="auto"
            />
          </Grid>
          
          <Grid item xs={12}>
            <Button
              type="submit"
              variant="contained"
              size="large"
              startIcon={loading ? <CircularProgress size={20} /> : <PlayArrow />}
              disabled={loading}
              sx={{ mt: 2 }}
            >
              {loading ? 'Creating Run...' : 'Start Analysis'}
            </Button>
          </Grid>
        </Grid>
      </Box>
    </Paper>
  );
}