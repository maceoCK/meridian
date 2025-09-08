'use client';

import React from 'react';
import { Typography, Box } from '@mui/material';
import InsightList from '@/components/insights/InsightList';
import { useSearchParams } from 'next/navigation';

export default function InsightsPage() {
  const searchParams = useSearchParams();
  const runId = searchParams.get('run_id') || undefined;

  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Insights {runId && `(Run: ${runId.slice(0, 8)}...)`}
      </Typography>
      <InsightList runId={runId} />
    </Box>
  );
}