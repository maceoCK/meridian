'use client';

import React, { use } from 'react';
import { Typography, Box } from '@mui/material';
import RunStatus from '@/components/runs/RunStatus';

export default function RunDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const resolvedParams = use(params);
  
  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Run Details
      </Typography>
      <RunStatus runId={resolvedParams.id} />
    </Box>
  );
}