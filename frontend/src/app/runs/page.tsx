'use client';

import React from 'react';
import { Typography, Box } from '@mui/material';
import RunList from '@/components/runs/RunList';

export default function RunsPage() {
  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Analysis Runs
      </Typography>
      <RunList />
    </Box>
  );
}