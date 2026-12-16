import React from 'react';
import { render, screen, waitFor, fireEvent } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { App } from '../App';

const response = data => ({ok:true, json:async()=>data});
afterEach(() => vi.unstubAllGlobals());

describe('analytics workflow', () => {
  it('navigates to Ask, submits a question and clears results when source changes', async () => {
    const fetch = vi.fn(async (url, options) => {
      if (url.endsWith('/dashboard/kpis')) return response({orders:4, revenue:100, aov:25});
      if (url.includes('/dashboard/revenue_trend') || url.includes('/dashboard/top_products')) return response({data:[]});
      if (url.includes('/history')) return response({items:[]});
      if (url.endsWith('/data-sources')) return response({items:[{id:'db-1', name:'Sales'}]});
      if (url.endsWith('/ask') && options.method === 'POST') return response({question:'Show orders',sql:'SELECT 1',data:[{orders:4}],insights:['Four orders']});
      throw new Error(`Unexpected request: ${url}`);
    });
    vi.stubGlobal('fetch', fetch);
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText('Total orders');
    await user.click(screen.getByRole('button', {name:'Ask'}));
    await user.type(screen.getByLabelText('Question'), 'Show orders');
    await user.click(screen.getAllByRole('button', {name:'Ask'})[1]);
    expect(await screen.findByText('Four orders')).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText('Data source'), 'db-1');
    expect(screen.queryByText('Four orders')).not.toBeInTheDocument();
    await waitFor(() => expect(fetch).toHaveBeenCalledWith('/api/ask', expect.objectContaining({method:'POST'})));
  });

  it('shows an API error rather than silently failing', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({ok:false, text:async()=>JSON.stringify({detail:'Service unavailable'})})));
    render(<App />);
    expect(await screen.findByRole('alert')).toHaveTextContent('Service unavailable');
  });

  it('does not offer saving a report for a connected source until the API supports source association', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url, options = {}) => {
      if (url.endsWith('/dashboard/kpis')) return response({orders:1});
      if (url.includes('/dashboard/revenue_trend') || url.includes('/dashboard/top_products')) return response({data:[]});
      if (url.includes('/history')) return response({items:[]});
      if (url.endsWith('/data-sources')) return response({items:[{id:'db-1',name:'Sales'}]});
      if (url.endsWith('/ask') && options.method === 'POST') return response({question:'Orders',sql:'SELECT 1 LIMIT 1',data:[],insights:[]});
      throw new Error(`Unexpected request: ${url}`);
    }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await screen.findByRole('button', {name:'Ask'}));
    await user.selectOptions(await screen.findByLabelText('Data source'), 'db-1');
    await user.type(screen.getByLabelText('Question'), 'Orders');
    await user.click(screen.getAllByRole('button', {name:'Ask'})[1]);
    expect(await screen.findByRole('button', {name:'Save as report'})).toBeDisabled();
  });

  it('does not let an earlier page request overwrite the current page', async () => {
    let resolveReports;
    const delayedReports = new Promise(resolve => { resolveReports = resolve; });
    vi.stubGlobal('fetch', vi.fn(async url => {
      if (url.endsWith('/dashboard/kpis')) return response({orders:1});
      if (url.includes('/dashboard/revenue_trend') || url.includes('/dashboard/top_products')) return response({data:[]});
      if (url.includes('/history')) return response({items:[]});
      if (url.endsWith('/reports')) return delayedReports;
      if (url.endsWith('/data-sources')) return response({items:[{id:'db-1', name:'Sales', is_active:true}]});
      throw new Error(`Unexpected request: ${url}`);
    }));
    const user = userEvent.setup();
    render(<App />);
    await screen.findByText('Total orders');
    await user.click(screen.getByRole('button', {name:'Reports'}));
    await user.click(screen.getByRole('button', {name:'Data Sources'}));
    expect(await screen.findByText('Sales')).toBeInTheDocument();
    resolveReports(response({items:[{id:'report-1',title:'Old report'}]}));
    await waitFor(() => expect(screen.getByText('Sales')).toBeInTheDocument());
    expect(screen.queryByText('Old report')).not.toBeInTheDocument();
  });

  it('uploads a CSV and asks a question against the uploaded session', async () => {
    const fetch = vi.fn(async (url, options = {}) => {
      if (url.endsWith('/dashboard/kpis')) return response({orders:1, revenue:10, aov:10});
      if (url.includes('/dashboard/revenue_trend') || url.includes('/dashboard/top_products')) return response({data:[]});
      if (url.includes('/history') || url.endsWith('/data-sources')) return response({items:[]});
      if (url.endsWith('/upload')) return response({session_id:'upload-123', row_count:1});
      if (url.endsWith('/upload/upload-123/ask')) return response({question:'Total revenue',sql:'SELECT * FROM uploaded_data LIMIT 1',data:[{revenue:10}],insights:['Revenue is 10']});
      throw new Error(`Unexpected request: ${url}`);
    });
    vi.stubGlobal('fetch', fetch);
    const user = userEvent.setup();
    const {container} = render(<App />);
    await screen.findByText('Total orders');
    await user.click(screen.getByRole('button', {name:'Data Sources'}));
    await user.click(await screen.findByRole('tab', {name:/upload file/i}));
    const file = new File(['revenue\n10'], 'sales.csv', {type:'text/csv'});
    fireEvent.drop(container.querySelector('.dropzone'), {dataTransfer:{files:[file]}});
    await user.click(screen.getByRole('button', {name:/upload and analyze/i}));
    expect(await screen.findByRole('option', {name:'File: sales.csv'})).toBeInTheDocument();
    await user.type(screen.getByLabelText('Question'), 'Total revenue');
    await user.click(screen.getAllByRole('button', {name:'Ask'})[1]);
    expect(await screen.findByText('Revenue is 10')).toBeInTheDocument();
    expect(screen.getByRole('button', {name:'Save as report'})).toBeDisabled();
    const uploadCall = fetch.mock.calls.find(([url]) => url.endsWith('/upload'));
    expect(uploadCall[1].body).toBeInstanceOf(FormData);
    expect(uploadCall[1].headers['Content-Type']).toBeUndefined();
  });
});
