'use client';

import React from 'react';
import { Typography, Box } from '@mui/material';
import CreateRunForm from '@/components/runs/CreateRunForm';

export default function NewRunPage() {
  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Create New Analysis Run
      </Typography>
      <CreateRunForm />
    </Box>
  );
}