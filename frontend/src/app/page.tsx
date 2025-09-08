'use client';

import React, { useEffect, useState } from 'react';
import {
  Grid,
  Paper,
  Typography,
  Box,
  Card,
  CardContent,
  Button,
  CircularProgress,
  Chip,
} from '@mui/material';
import {
  PlayArrow,
  Insights,
  Source,
  TrendingUp,
  CheckCircle,
  Error,
  HourglassEmpty,
} from '@mui/icons-material';
import { useRouter } from 'next/navigation';
import { healthService, runsService, insightsService } from '@/lib/api/services';
import { HealthResponse, Run } from '@/lib/api/types';

export default function DashboardPage() {
  const router = useRouter();
  const [loading, setLoading] = useState(true);
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [recentRuns, setRecentRuns] = useState<Run[]>([]);
  const [stats, setStats] = useState({
    totalRuns: 0,
    completedRuns: 0,
    totalInsights: 0,
    activeRuns: 0,
  });

  useEffect(() => {
    const fetchDashboardData = async () => {
      try {
        // Fetch health status
        const healthData = await healthService.check();
        setHealth(healthData);

        // Fetch recent runs
        const runsData = await runsService.list(1, 5);
        setRecentRuns(runsData.runs);
        
        // Fetch insights count
        const insightsData = await insightsService.list(undefined, 1, 1);
        
        // Calculate stats
        const completed = runsData.runs.filter(r => r.status === 'completed').length;
        const active = runsData.runs.filter(r => r.status === 'processing' || r.status === 'queued').length;
        
        setStats({
          totalRuns: runsData.total,
          completedRuns: completed,
          totalInsights: insightsData.total,
          activeRuns: active,
        });
      } catch (error) {
        console.error('Failed to fetch dashboard data:', error);
      } finally {
        setLoading(false);
      }
    };

    fetchDashboardData();
  }, []);

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'completed':
        return <CheckCircle color="success" />;
      case 'failed':
        return <Error color="error" />;
      case 'processing':
        return <HourglassEmpty color="primary" />;
      default:
        return <HourglassEmpty />;
    }
  };

  if (loading) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Dashboard
      </Typography>
      
      <Grid container spacing={3}>
        {/* Stats Cards */}
        <Grid size={{ xs: 12, md: 3 }}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <PlayArrow color="primary" />
                <Typography variant="h6" sx={{ ml: 1 }}>
                  Total Runs
                </Typography>
              </Box>
              <Typography variant="h3">{stats.totalRuns}</Typography>
            </CardContent>
          </Card>
        </Grid>
        
        <Grid size={{ xs: 12, md: 3 }}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <CheckCircle color="success" />
                <Typography variant="h6" sx={{ ml: 1 }}>
                  Completed
                </Typography>
              </Box>
              <Typography variant="h3">{stats.completedRuns}</Typography>
            </CardContent>
          </Card>
        </Grid>
        
        <Grid size={{ xs: 12, md: 3 }}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <Insights color="secondary" />
                <Typography variant="h6" sx={{ ml: 1 }}>
                  Insights
                </Typography>
              </Box>
              <Typography variant="h3">{stats.totalInsights}</Typography>
            </CardContent>
          </Card>
        </Grid>
        
        <Grid size={{ xs: 12, md: 3 }}>
          <Card>
            <CardContent>
              <Box sx={{ display: 'flex', alignItems: 'center', mb: 2 }}>
                <TrendingUp color="info" />
                <Typography variant="h6" sx={{ ml: 1 }}>
                  Active Runs
                </Typography>
              </Box>
              <Typography variant="h3">{stats.activeRuns}</Typography>
            </CardContent>
          </Card>
        </Grid>
        
        {/* System Health */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              System Health
            </Typography>
            {health && (
              <Box>
                <Typography variant="body2" color="text.secondary">
                  Version: {health.version}
                </Typography>
                <Box sx={{ mt: 2 }}>
                  {Object.entries(health.dependencies).map(([key, value]) => (
                    <Box key={key} sx={{ display: 'flex', justifyContent: 'space-between', mb: 1 }}>
                      <Typography variant="body2">
                        {key.replace('_', ' ').toUpperCase()}
                      </Typography>
                      <Chip
                        label={value}
                        size="small"
                        color={value === 'available' || value === 'connected' ? 'success' : 'error'}
                      />
                    </Box>
                  ))}
                </Box>
              </Box>
            )}
          </Paper>
        </Grid>
        
        {/* Recent Runs */}
        <Grid size={{ xs: 12, md: 6 }}>
          <Paper sx={{ p: 3 }}>
            <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 2 }}>
              <Typography variant="h6">
                Recent Runs
              </Typography>
              <Button size="small" onClick={() => router.push('/runs')}>
                View All
              </Button>
            </Box>
            {recentRuns.map((run) => (
              <Box
                key={run.run_id}
                sx={{
                  display: 'flex',
                  alignItems: 'center',
                  p: 1,
                  mb: 1,
                  bgcolor: 'grey.50',
                  borderRadius: 1,
                  cursor: 'pointer',
                  '&:hover': { bgcolor: 'grey.100' },
                }}
                onClick={() => router.push(`/runs/${run.run_id}`)}
              >
                {getStatusIcon(run.status)}
                <Typography variant="body2" sx={{ ml: 2, flex: 1 }} noWrap>
                  {run.prompt}
                </Typography>
              </Box>
            ))}
          </Paper>
        </Grid>
        
        {/* Quick Actions */}
        <Grid size={12}>
          <Paper sx={{ p: 3 }}>
            <Typography variant="h6" gutterBottom>
              Quick Actions
            </Typography>
            <Grid container spacing={2}>
              <Grid>
                <Button
                  variant="contained"
                  startIcon={<PlayArrow />}
                  onClick={() => router.push('/runs/new')}
                >
                  New Analysis Run
                </Button>
              </Grid>
              <Grid>
                <Button
                  variant="outlined"
                  startIcon={<Insights />}
                  onClick={() => router.push('/insights')}
                >
                  View Insights
                </Button>
              </Grid>
              <Grid>
                <Button
                  variant="outlined"
                  startIcon={<Source />}
                  onClick={() => router.push('/sources')}
                >
                  Manage Sources
                </Button>
              </Grid>
            </Grid>
          </Paper>
        </Grid>
      </Grid>
    </Box>
  );
}
