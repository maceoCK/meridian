'use client';

import React, { useEffect, useState } from 'react';
import {
  Typography,
  Box,
  Paper,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  Button,
  IconButton,
  CircularProgress,
  Dialog,
  DialogTitle,
  DialogContent,
  DialogActions,
  TextField,
} from '@mui/material';
import { Upload, Delete, Refresh } from '@mui/icons-material';
import { format } from 'date-fns';
import { sourcesService } from '@/lib/api/services';
import { Source, SourceResultItem, SourceResultDetail } from '@/lib/api/types';
import { useStore } from '@/lib/store/useStore';

export default function SourcesPage() {
  const { sources, setSources, sourceLoading, setSourceLoading, setNotification } = useStore();
  const [uploadDialogOpen, setUploadDialogOpen] = useState(false);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [description, setDescription] = useState('');
  const [webSources, setWebSources] = useState<SourceResultItem[]>([]);
  const [runFilter, setRunFilter] = useState<string>('');
  const [search, setSearch] = useState<string>('');
  const [detailOpen, setDetailOpen] = useState(false);
  const [detail, setDetail] = useState<SourceResultDetail | null>(null);

  const fetchSources = async () => {
    setSourceLoading(true);
    try {
      const data = await sourcesService.list();
      setSources(data);
      // Fetch web source results (first page)
      const web = await sourcesService.listResults({
        run_id: runFilter || undefined,
        page: 1,
        size: 20,
        search: search || undefined,
      });
      setWebSources(web);
    } catch (error) {
      setNotification({
        message: 'Failed to fetch sources',
        type: 'error',
      });
    } finally {
      setSourceLoading(false);
    }
  };

  useEffect(() => {
    fetchSources();
  }, []);

  const handleUpload = async () => {
    if (!selectedFile) {
      setNotification({
        message: 'Please select a file',
        type: 'error',
      });
      return;
    }

    try {
      await sourcesService.upload({
        file: selectedFile,
        description,
      });
      setNotification({
        message: 'File uploaded successfully',
        type: 'success',
      });
      setUploadDialogOpen(false);
      setSelectedFile(null);
      setDescription('');
      fetchSources();
    } catch (error) {
      setNotification({
        message: 'Failed to upload file',
        type: 'error',
      });
    }
  };

  const handleDelete = async (id: string) => {
    if (!confirm('Are you sure you want to delete this source?')) {
      return;
    }

    try {
      await sourcesService.delete(id);
      setNotification({
        message: 'Source deleted successfully',
        type: 'success',
      });
      fetchSources();
    } catch (error) {
      setNotification({
        message: 'Failed to delete source',
        type: 'error',
      });
    }
  };

  const formatFileSize = (bytes: number) => {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return Math.round(bytes / Math.pow(k, i) * 100) / 100 + ' ' + sizes[i];
  };

  const openDetail = async (id: string) => {
    try {
      const data = await sourcesService.getResult(id);
      setDetail(data);
      setDetailOpen(true);
    } catch (error) {
      setNotification({ message: 'Failed to load source detail', type: 'error' });
    }
  };

  if (sourceLoading && sources.length === 0) {
    return (
      <Box sx={{ display: 'flex', justifyContent: 'center', p: 4 }}>
        <CircularProgress />
      </Box>
    );
  }

  return (
    <Box>
      <Box sx={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', mb: 3 }}>
        <Typography variant="h4">
          Sources
        </Typography>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1 }}>
          <TextField
            size="small"
            placeholder="Filter by Run ID"
            value={runFilter}
            onChange={(e) => setRunFilter(e.target.value)}
          />
          <TextField
            size="small"
            placeholder="Search web sources"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Button
            startIcon={<Refresh />}
            onClick={fetchSources}
            sx={{ mr: 1 }}
          >
            Refresh
          </Button>
          <Button
            variant="contained"
            startIcon={<Upload />}
            onClick={() => setUploadDialogOpen(true)}
          >
            Upload Source
          </Button>
        </Box>
      </Box>

      <TableContainer component={Paper}>
        <Table>
          <TableHead>
            <TableRow>
              <TableCell>Name</TableCell>
              <TableCell>Type</TableCell>
              <TableCell>Size</TableCell>
              <TableCell>Description</TableCell>
              <TableCell>Created</TableCell>
              <TableCell>Actions</TableCell>
            </TableRow>
          </TableHead>
          <TableBody>
            {sources.map((source) => (
              <TableRow key={source.id}>
                <TableCell>{source.name}</TableCell>
                <TableCell>{source.source_type}</TableCell>
                <TableCell>{formatFileSize(source.file_size)}</TableCell>
                <TableCell>{source.description || '-'}</TableCell>
                <TableCell>
                  {format(new Date(source.created_at), 'MMM dd, yyyy')}
                </TableCell>
                <TableCell>
                  <IconButton
                    size="small"
                    onClick={() => handleDelete(source.id)}
                  >
                    <Delete />
                  </IconButton>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      </TableContainer>

      {sources.length === 0 && !sourceLoading && (
        <Paper sx={{ p: 4, textAlign: 'center', mt: 3 }}>
          <Typography variant="h6" color="text.secondary">
            No sources uploaded yet
          </Typography>
          <Typography variant="body2" color="text.secondary">
            Upload documents to use as context for analysis
          </Typography>
        </Paper>
      )}

      <Box sx={{ mt: 4 }}>
        <Typography variant="h5" gutterBottom>
          Web Sources (Fetched Pages)
        </Typography>
        <TableContainer component={Paper}>
          <Table>
            <TableHead>
              <TableRow>
                <TableCell>Source Name</TableCell>
                <TableCell>URL</TableCell>
                <TableCell>Run</TableCell>
                <TableCell>Words</TableCell>
                <TableCell>Created</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {webSources.map((ws) => (
                <TableRow key={ws.id} hover onClick={() => openDetail(ws.id)} sx={{ cursor: 'pointer' }}>
                  <TableCell>{ws.source_name}</TableCell>
                  <TableCell>
                    {ws.url ? (
                      <a href={ws.url} target="_blank" rel="noreferrer">
                        {ws.url}
                      </a>
                    ) : '-'}
                  </TableCell>
                  <TableCell>{ws.run_id.slice(0, 8)}...</TableCell>
                  <TableCell>{ws.word_count ?? '-'}</TableCell>
                  <TableCell>{format(new Date(ws.created_at), 'MMM dd, yyyy')}</TableCell>
                </TableRow>
              ))}
              {webSources.length === 0 && (
                <TableRow>
                  <TableCell colSpan={5}>
                    <Typography variant="body2" color="text.secondary">
                      No web sources found
                    </Typography>
                  </TableCell>
                </TableRow>
              )}
            </TableBody>
          </Table>
        </TableContainer>
      </Box>

      <Dialog open={uploadDialogOpen} onClose={() => setUploadDialogOpen(false)} maxWidth="sm" fullWidth>
        <DialogTitle>Upload Source File</DialogTitle>
        <DialogContent>
          <Box sx={{ mt: 2 }}>
            <input
              type="file"
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
              accept=".txt,.md,.json,.csv,.pdf,.docx"
            />
            <TextField
              fullWidth
              label="Description (Optional)"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              multiline
              rows={2}
              sx={{ mt: 2 }}
            />
            {selectedFile && (
              <Typography variant="body2" sx={{ mt: 2 }}>
                Selected: {selectedFile.name} ({formatFileSize(selectedFile.size)})
              </Typography>
            )}
          </Box>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setUploadDialogOpen(false)}>Cancel</Button>
          <Button onClick={handleUpload} variant="contained" disabled={!selectedFile}>
            Upload
          </Button>
        </DialogActions>
      </Dialog>

      <Dialog open={detailOpen} onClose={() => setDetailOpen(false)} maxWidth="md" fullWidth>
        <DialogTitle>{detail?.source_name || 'Source Detail'}</DialogTitle>
        <DialogContent dividers>
          <Typography variant="body2" color="text.secondary" sx={{ mb: 1 }}>
            {detail?.url ? (
              <a href={detail.url} target="_blank" rel="noreferrer">{detail.url}</a>
            ) : 'No URL'}
          </Typography>
          <Paper variant="outlined" sx={{ p: 2, whiteSpace: 'pre-wrap', fontFamily: 'monospace', fontSize: '0.9rem' }}>
            {detail?.content || 'No content'}
          </Paper>
        </DialogContent>
        <DialogActions>
          <Button onClick={() => setDetailOpen(false)}>Close</Button>
        </DialogActions>
      </Dialog>
    </Box>
  );
}