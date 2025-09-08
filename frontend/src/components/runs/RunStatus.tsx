'use client';

import React, { useEffect, useState } from 'react';
import {
  Paper,
  Box,
  Typography,
  LinearProgress,
  Chip,
  Grid,
  Card,
  CardContent,
  List,
  ListItem,
  ListItemText,
  ListItemIcon,
  Alert,
  Button,
  Divider,
} from '@mui/material';
import {
  CheckCircle,
  Error,
  HourglassEmpty,
  PlayCircleFilled,
  Cancel,
  Refresh,
  Insights,
  Source,
} from '@mui/icons-material';
import { format } from 'date-fns';
import { runsService } from '@/lib/api/services';
import { Run, RunStatus as RunStatusType, RunStage } from '@/lib/api/types';
import { useRouter } from 'next/navigation';

interface RunStatusProps {
  runId: string;
}

export default function RunStatus({ runId }: RunStatusProps) {
  const router = useRouter();
  const [run, setRun] = useState<Run | null>(null);
  const [runStatus, setRunStatus] = useState<RunStatusType | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchRunDetails = async () => {
    try {
      const [runData, statusData] = await Promise.all([
        runsService.get(runId),
        runsService.getStatus(runId),
      ]);
      setRun(runData);
      setRunStatus(statusData);
      setError(null);
    } catch (err: any) {
      setError(err.response?.data?.detail || 'Failed to fetch run details');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchRunDetails();
    
    // Poll for updates while processing
    const interval = setInterval(() => {
      if (run?.status === 'processing' || run?.status === 'queued') {
        fetchRunDetails();
      }
    }, 2000);
    
    return () => clearInterval(interval);
  }, [runId, run?.status]);

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle color="success" />;
      case 'failed':
        return <Error color="error" />;
      case 'processing':
        return <PlayCircleFilled color="primary" />;
      case 'queued':
        return <HourglassEmpty />;
      case 'cancelled':
        return <Cancel color="warning" />;
      default:
        return <HourglassEmpty />;
    }
  };

  const getStageIcon = (stage: string, status: string) => {
    if (status === 'completed') {
      return <CheckCircle color="success" fontSize="small" />;
    } else if (status === 'processing') {
      return <PlayCircleFilled color="primary" fontSize="small" />;
    } else if (status === 'failed') {
      return <Error color="error" fontSize="small" />;
    }
    return <HourglassEmpty fontSize="small" />;
  };

  if (loading) {
    return (
      <Box sx={{ width: '100%' }}>
        <LinearProgress />
      </Box>
    );
  }

  if (error || !run) {
    return (
      <Alert severity="error" action={
        <Button color="inherit" size="small" onClick={fetchRunDetails}>
          Retry
        </Button>
      }>
        {error || 'Run not found'}
      </Alert>
    );
  }

  return (
    <Box>
      <Paper sx={{ p: 3, mb: 3 }}>
        <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
          <Box sx={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            {getStatusIcon(run.status)}
            <Typography variant="h5">
              Run Status
            </Typography>
            <Chip
              label={run.status.toUpperCase()}
              color={run.status === 'completed' ? 'success' : 
                     run.status === 'failed' ? 'error' :
                     run.status === 'processing' ? 'primary' : 'default'}
            />
          </Box>
          <Button
            startIcon={<Refresh />}
            onClick={fetchRunDetails}
          >
            Refresh
          </Button>
        </Box>
        
        <Typography variant="body1" color="text.secondary" paragraph>
          {run.prompt}
        </Typography>
        
        <Grid container spacing={2}>
          <Grid item xs={12} md={6}>
            <Typography variant="caption" color="text.secondary">
              Created
            </Typography>
            <Typography variant="body2">
              {format(new Date(run.created_at), 'MMM dd, yyyy HH:mm:ss')}
            </Typography>
          </Grid>
          <Grid item xs={12} md={6}>
            <Typography variant="caption" color="text.secondary">
              Last Updated
            </Typography>
            <Typography variant="body2">
              {format(new Date(run.updated_at), 'MMM dd, yyyy HH:mm:ss')}
            </Typography>
          </Grid>
        </Grid>
        
        {runStatus && (
          <Box sx={{ mt: 3 }}>
            <Typography variant="subtitle2" gutterBottom>
              Overall Progress
            </Typography>
            <LinearProgress
              variant="determinate"
              value={runStatus.progress * 100}
              sx={{ height: 8, borderRadius: 4 }}
            />
            <Typography variant="caption" color="text.secondary">
              {Math.round(runStatus.progress * 100)}% Complete
            </Typography>
          </Box>
        )}
      </Paper>
      
      {runStatus && runStatus.stages.length > 0 && (
        <Paper sx={{ p: 3, mb: 3 }}>
          <Typography variant="h6" gutterBottom>
            Pipeline Stages
          </Typography>
          <List>
            {runStatus.stages.map((stage, index) => (
              <React.Fragment key={stage.stage}>
                <ListItem>
                  <ListItemIcon>
                    {getStageIcon(stage.stage, stage.status)}
                  </ListItemIcon>
                  <ListItemText
                    primary={stage.stage.replace('_', ' ').toUpperCase()}
                    secondary={
                      <Box>
                        <Typography variant="caption">
                          {stage.message}
                        </Typography>
                        {stage.status === 'processing' && (
                          <LinearProgress
                            variant="determinate"
                            value={stage.progress * 100}
                            sx={{ mt: 1 }}
                          />
                        )}
                      </Box>
                    }
                  />
                </ListItem>
                {index < runStatus.stages.length - 1 && <Divider />}
              </React.Fragment>
            ))}
          </List>
        </Paper>
      )}
      
      {runStatus && (run.status === 'completed' || run.status === 'failed') && (
        <Grid container spacing={3}>
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
                  <Insights />
                  <Typography variant="h6">Insights</Typography>
                </Box>
                <Typography variant="h3">
                  {runStatus.insights_count}
                </Typography>
                <Button
                  size="small"
                  sx={{ mt: 1 }}
                  onClick={() => router.push(`/insights?run_id=${runId}`)}
                >
                  View Insights
                </Button>
              </CardContent>
            </Card>
          </Grid>
          
          <Grid item xs={12} md={6}>
            <Card>
              <CardContent>
                <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, mb: 2 }}>
                  <Source />
                  <Typography variant="h6">Sources</Typography>
                </Box>
                <Typography variant="h3">
                  {runStatus.sources_count}
                </Typography>
                <Typography variant="caption" color="text.secondary">
                  Processed sources
                </Typography>
              </CardContent>
            </Card>
          </Grid>
        </Grid>
      )}
      
      {run.error && (
        <Alert severity="error" sx={{ mt: 3 }}>
          <Typography variant="subtitle2" gutterBottom>
            Error Details
          </Typography>
          <Typography variant="body2">
            {run.error}
          </Typography>
        </Alert>
      )}
    </Box>
  );
}