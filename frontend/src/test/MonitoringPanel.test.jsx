import React from 'react';
import { render, screen } from '@testing-library/react';
import { afterEach, expect, it, vi } from 'vitest';
import MonitoringPanel from '../features/admin/MonitoringPanel';

afterEach(() => vi.unstubAllGlobals());

it('shows recent Langfuse observations and issues', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({
    status: 'ok', checked_at: '2026-12-16T12:00:00Z', items: [
      { id: '1', name: 'generate_plan', model: 'local-model', level: 'ERROR', started_at: '2026-12-16T11:00:00Z', ended_at: '2026-12-16T11:00:01Z', usage: { input: 10, output: 5 } },
    ],
  }) }));
  render(<MonitoringPanel />);
  expect(await screen.findByText('generate_plan')).toBeInTheDocument();
  expect(screen.getByText('ERROR')).toBeInTheDocument();
  expect(screen.getByText('15')).toBeInTheDocument();
});

it('explains when Langfuse is not configured', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: true, json: async () => ({ status: 'not_configured', items: [] }) }));
  render(<MonitoringPanel />);
  expect(await screen.findByText(/Langfuse is not configured/)).toBeInTheDocument();
});
