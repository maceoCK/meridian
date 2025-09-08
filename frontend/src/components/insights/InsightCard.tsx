'use client';

import React, { useState } from 'react';
import {
  Card,
  CardContent,
  Typography,
  Box,
  Chip,
  LinearProgress,
  Accordion,
  AccordionSummary,
  AccordionDetails,
  IconButton,
  Tooltip,
  Stack,
  Grid,
} from '@mui/material';
import {
  ExpandMore,
  ContentCopy,
  OpenInNew,
  TrendingUp,
  Psychology,
} from '@mui/icons-material';
import { format } from 'date-fns';
import { Insight } from '@/lib/api/types';

interface InsightCardProps {
  insight: Insight;
}

export default function InsightCard({ insight }: InsightCardProps) {
  const [expanded, setExpanded] = useState(false);

  const handleCopy = () => {
    navigator.clipboard.writeText(insight.content);
  };

  const getTypeColor = (type: string | undefined) => {
    if (!type) return 'default';
    switch (type.toLowerCase()) {
      case 'trend':
        return 'primary';
      case 'opportunity':
        return 'success';
      case 'risk':
        return 'error';
      case 'insight':
        return 'info';
      default:
        return 'default';
    }
  };

  const getConfidenceColor = (score: number) => {
    if (score >= 0.8) return 'success';
    if (score >= 0.5) return 'warning';
    return 'error';
  };

  return (
    <Card>
      <CardContent>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', mb: 2 }}>
          <Box sx={{ flex: 1 }}>
            <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 1 }}>
              <Chip
                label={insight.insight_type || 'Insight'}
                size="small"
                color={getTypeColor(insight.insight_type) as any}
                icon={<Psychology />}
              />
              {insight.extra_metadata?.tags?.map((tag) => (
                <Chip key={tag} label={tag} size="small" variant="outlined" />
              ))}
            </Box>
            
            {insight.title && (
              <Typography variant="h6" gutterBottom>
                {insight.title}
              </Typography>
            )}
            <Typography variant="body1" paragraph>
              {insight.content}
            </Typography>
          </Box>
          
          <Box sx={{ display: 'flex', gap: 1 }}>
            <Tooltip title="Copy insight">
              <IconButton size="small" onClick={handleCopy}>
                <ContentCopy fontSize="small" />
              </IconButton>
            </Tooltip>
          </Box>
        </Box>
        
        <Grid container spacing={2} sx={{ mb: 2 }}>
          <Grid item xs={12} md={insight.importance_score && insight.importance_score > 0 ? 6 : 12}>
            <Box>
              <Typography variant="caption" color="text.secondary">
                Confidence Score
              </Typography>
              <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                <LinearProgress
                  variant="determinate"
                  value={insight.confidence_score * 100}
                  color={getConfidenceColor(insight.confidence_score) as any}
                  sx={{ flex: 1, height: 6, borderRadius: 3 }}
                />
                <Typography variant="body2">
                  {(insight.confidence_score * 100).toFixed(0)}%
                </Typography>
              </Box>
            </Box>
          </Grid>
          
          {insight.importance_score !== undefined && insight.importance_score !== null && insight.importance_score > 0 && (
            <Grid item xs={12} md={6}>
              <Box>
                <Typography variant="caption" color="text.secondary">
                  Importance Score
                </Typography>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
                  <LinearProgress
                    variant="determinate"
                    value={insight.importance_score * 100}
                    color="secondary"
                    sx={{ flex: 1, height: 6, borderRadius: 3 }}
                  />
                  <Typography variant="body2">
                    {(insight.importance_score * 100).toFixed(0)}%
                  </Typography>
                </Box>
              </Box>
            </Grid>
          )}
        </Grid>
        
        {(insight.extra_metadata?.entities?.length > 0 || 
          insight.extra_metadata?.evidence_count > 0) && (
          <Accordion
            expanded={expanded}
            onChange={() => setExpanded(!expanded)}
            elevation={0}
            sx={{ bgcolor: 'grey.50' }}
          >
            <AccordionSummary expandIcon={<ExpandMore />}>
              <Typography variant="subtitle2">
                Details & Evidence
              </Typography>
            </AccordionSummary>
            <AccordionDetails>
              {insight.extra_metadata?.entities?.length > 0 && (
                <Box sx={{ mb: 2 }}>
                  <Typography variant="caption" color="text.secondary">
                    Entities
                  </Typography>
                  <Stack direction="row" spacing={1} flexWrap="wrap" sx={{ mt: 1 }}>
                    {insight.extra_metadata.entities.map((entity, index) => (
                      <Chip
                        key={index}
                        label={entity}
                        size="small"
                        variant="outlined"
                      />
                    ))}
                  </Stack>
                </Box>
              )}
              
              {insight.extra_metadata?.evidence_count > 0 && (
                <Box>
                  <Typography variant="caption" color="text.secondary">
                    Evidence Sources
                  </Typography>
                  <Typography variant="body2">
                    {insight.extra_metadata.evidence_count} supporting sources
                  </Typography>
                </Box>
              )}
            </AccordionDetails>
          </Accordion>
        )}
        
        <Box sx={{ mt: 2, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <Typography variant="caption" color="text.secondary">
            {format(new Date(insight.created_at), 'MMM dd, yyyy HH:mm')}
          </Typography>
          
          <Typography variant="caption" color="text.secondary">
            ID: {insight.id.slice(0, 8)}...
          </Typography>
        </Box>
      </CardContent>
    </Card>
  );
}