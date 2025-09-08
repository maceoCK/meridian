'use client';

import React from 'react';
import {
  Typography,
  Box,
  Paper,
  TextField,
  Button,
  Grid,
  Divider,
} from '@mui/material';
import { Save } from '@mui/icons-material';

export default function SettingsPage() {
  return (
    <Box>
      <Typography variant="h4" gutterBottom>
        Settings
      </Typography>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          API Configuration
        </Typography>
        <Divider sx={{ mb: 2 }} />
        
        <Grid container spacing={3}>
          <Grid item xs={12} md={6}>
            <TextField
              fullWidth
              label="API Endpoint"
              defaultValue="http://localhost:8000/api/v1"
              helperText="Backend API endpoint"
            />
          </Grid>
          <Grid item xs={12} md={6}>
            <TextField
              fullWidth
              label="API Key"
              type="password"
              defaultValue="test-api-key-1"
              helperText="Authentication API key"
            />
          </Grid>
        </Grid>
      </Paper>

      <Paper sx={{ p: 3, mb: 3 }}>
        <Typography variant="h6" gutterBottom>
          Default Run Options
        </Typography>
        <Divider sx={{ mb: 2 }} />
        
        <Grid container spacing={3}>
          <Grid item xs={12} md={4}>
            <TextField
              fullWidth
              label="Max Sources"
              type="number"
              defaultValue={5}
              helperText="Default maximum sources to fetch"
            />
          </Grid>
          <Grid item xs={12} md={4}>
            <TextField
              fullWidth
              label="Confidence Threshold"
              type="number"
              defaultValue={0.3}
              inputProps={{ min: 0, max: 1, step: 0.1 }}
              helperText="Minimum confidence score"
            />
          </Grid>
          <Grid item xs={12} md={4}>
            <TextField
              fullWidth
              label="Similarity Threshold"
              type="number"
              defaultValue={0.75}
              inputProps={{ min: 0, max: 1, step: 0.05 }}
              helperText="Similarity threshold for merging"
            />
          </Grid>
        </Grid>
      </Paper>

      <Paper sx={{ p: 3 }}>
        <Typography variant="h6" gutterBottom>
          Display Preferences
        </Typography>
        <Divider sx={{ mb: 2 }} />
        
        <Grid container spacing={3}>
          <Grid item xs={12} md={6}>
            <TextField
              fullWidth
              label="Items Per Page"
              type="number"
              defaultValue={20}
              helperText="Default pagination size"
            />
          </Grid>
          <Grid item xs={12} md={6}>
            <TextField
              fullWidth
              label="Refresh Interval (seconds)"
              type="number"
              defaultValue={2}
              helperText="Status refresh interval"
            />
          </Grid>
        </Grid>
      </Paper>

      <Box sx={{ mt: 3 }}>
        <Button variant="contained" startIcon={<Save />}>
          Save Settings
        </Button>
      </Box>
    </Box>
  );
}