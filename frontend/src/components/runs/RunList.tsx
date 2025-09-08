'use client';

import React, { useEffect, useState } from 'react';
import {
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Chip,
  IconButton,
  Typography,
  Box,
  CircularProgress,
  Button,
  TablePagination,
} from '@mui/material';
import {
  Visibility,
  Cancel,
  Refresh,
  PlayArrow,
} from '@mui/icons-material';
import { format } from 'date-fns';
import { runsService } from '@/lib/api/services';
import { Run } from '@/lib/api/types';
import { useStore } from '@/lib/store/useStore';
import { useRouter } from 'next/navigation';

export default function RunList() {
  const router = useRouter();
  const { runs, setRuns, runLoading, setRunLoading, setNotification } = useStore();
  const [page, setPage] = useState(0);
  const [rowsPerPage, setRowsPerPage] = useState(10);
  const [totalRuns, setTotalRuns] = useState(0);

  const fetchRuns = async () => {
    setRunLoading(true);
    try {
      const response = await runsService.list(page + 1, rowsPerPage);
      setRuns(response.runs);
      setTotalRuns(response.total);
    } catch (error: any) {
      setNotification({
        message: 'Failed to fetch runs',
        type: 'error',
      });
    } finally {
      setRunLoading(false);
    }
  };

  useEffect(() => {
    fetchRuns();
  }, [page, rowsPerPage]);

  const handleChangePage = (event: unknown, newPage: number) => {
    setPage(newPage);
  };

  const handleChangeRowsPerPage = (event: React.ChangeEvent<HTMLInputElement>) => {
    setRowsPerPage(parseInt(event.target.value, 10));
    setPage(0);
  };

  const handleCancelRun = async (runId: string) => {
    try {
      await runsService.cancel(runId);
      setNotification({
        message: 'Run cancelled successfully',
        type: 'success',
      });
      fetchRuns();
    } catch (error: any) {
      setNotification({
        message: 'Failed to cancel run',
        type: 'error',
      });
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'completed':
        return 'success';
      case 'failed':
        return 'error';
      case 'processing':
        return 'primary';
      case 'queued':
        return 'default';
      case 'cancelled':
        return 'warning';
      default:
        return 'default';
    }
  };

  if (runLoading && runs.length === 0) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Paper sx={{ width: '100%', overflow: 'hidden' }}>
      <Box sx={{ p: 2, display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
        <Typography variant="h6">Analysis Runs</Typography>
        <Box>
          <Button
            startIcon={<Refresh />}
            onClick={fetchRuns}
            sx={{ mr: 1 }}
          >
            Refresh
          </Button>
          <Button
            variant="contained"
            startIcon={<PlayArrow />}
            onClick={() => router.push('/runs/new')}
          >
            New Run
          </Button>
        </Box>
      </Box>
      
      <TableContainer>
        <Table stickyHeader>
          <TableHead>
            <TableRow>
              <TableCell>Status</TableCell>
              <TableCell>Prompt</TableCell>
              <TableCell>Created</TableCell>
              <TableCell>Sources</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {runs.map((run) => (
              <TableRow key={run.run_id} hover>
                <TableCell>
                  <Chip
                    label={run.status}
                    color={getStatusColor(run.status) as any}
                    size="small"
                  />
                </TableCell>
                <TableCell>
                  <Typography variant="body2" noWrap sx={{ maxWidth: 300 }}>
                    {run.prompt}
                  </Typography>
                </TableCell>
                <TableCell>
                  {format(new Date(run.created_at), 'MMM dd, yyyy HH:mm')}
                </TableCell>
                <TableCell>{run.options.max_sources}</TableCell>
                <TableCell>
                  <IconButton
                    size="small"
                    onClick={() => router.push(`/runs/${run.run_id}`)}
                  >
                    <Visibility />
                  </IconButton>
                  {(run.status === 'processing' || run.status === 'queued') && (
                    <IconButton
                      size="small"
                      onClick={() => handleCancelRun(run.run_id)}
                    >
                      <Cancel />
                    </IconButton>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>
      
      <TablePagination
        rowsPerPageOptions={[5, 10, 25]}
        component="div"
        count={totalRuns}
        rowsPerPage={rowsPerPage}
        page={page}
        onPageChange={handleChangePage}
        onRowsPerPageChange={handleChangeRowsPerPage}
      />
    </Paper>
  );
}