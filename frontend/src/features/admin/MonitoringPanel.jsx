import React, { useCallback, useEffect, useRef, useState } from 'react';
import { RefreshCw } from 'lucide-react';
import { request } from '../../api/client';

export default function MonitoringPanel() {
  const [data, setData] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const active = useRef(null);

  const refresh = useCallback(async () => {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setLoading(true);
    try {
      const result = await request('/admin/monitoring', { signal: controller.signal });
      if (!controller.signal.aborted) { setData(result); setError(''); }
    } catch (err) {
      if (!controller.signal.aborted) setError(err.message);
    } finally {
      if (active.current === controller) active.current = null;
      if (!controller.signal.aborted) setLoading(false);
    }
  }, []);

  useEffect(() => {
    refresh();
    const timer = setInterval(refresh, 15000);
    return () => { clearInterval(timer); active.current?.abort(); active.current = null; };
  }, [refresh]);

  const rows = data?.items || [];
  const issues = rows.filter(row => ['ERROR', 'WARNING'].includes(row.level));
  const tokenRows = rows.filter(row => Object.keys(row.usage || {}).length);
  const tokens = tokenRows.reduce((sum, row) => sum + (row.usage.total ?? ((row.usage.input || 0) + (row.usage.output || 0))), 0);
  const durations = rows.map(row => Date.parse(row.ended_at) - Date.parse(row.started_at)).filter(value => Number.isFinite(value) && value >= 0);
  const average = durations.length ? `${Math.round(durations.reduce((a, b) => a + b, 0) / durations.length)} ms` : '—';

  return <div role="tabpanel" aria-label="AI monitoring">
    <div className="section-head"><div><h2>AI monitoring</h2><p>Last 24 hours, up to 100 recent observations. Refreshes every 15 seconds.</p></div><button className="secondary" onClick={refresh} disabled={loading} title="Refresh monitoring" aria-label="Refresh monitoring"><RefreshCw size={16}/></button></div>
    {error && <div className="error" role="alert">Monitoring request failed: {error}</div>}
    {loading && !data && <div className="loading">Loading monitoring data...</div>}
    {data?.status === 'not_configured' && <div className="panel">Langfuse is not configured. Add its URL and API keys to the backend environment.</div>}
    {data?.status === 'unavailable' && <div className="panel" role="alert">Langfuse is unavailable. Check the server, credentials, and API compatibility.</div>}
    {data?.status === 'ok' && <>
      <p className="monitoring-updated">Last checked: {new Date(data.checked_at).toLocaleString()}</p>
      <div className="metrics">
        {[['Observations', rows.length], ['Warnings and errors', issues.length], ['Tokens reported', tokenRows.length ? tokens.toLocaleString() : '—'], ['Average latency', average]].map(([label, value]) => <div className="metric" key={label}><span>{label}</span><strong>{value}</strong></div>)}
      </div>
      <section className="panel"><h2>Recent observations</h2>
        {rows.length ? <div className="table-wrap"><table><thead><tr><th>Time</th><th>Operation</th><th>Model</th><th>Status</th><th>Latency</th></tr></thead><tbody>{rows.map((row, index) => {
          const duration = Date.parse(row.ended_at) - Date.parse(row.started_at);
          return <tr key={row.id || index}><td>{row.started_at ? new Date(row.started_at).toLocaleString() : '—'}</td><td>{row.name || '—'}</td><td>{row.model || '—'}</td><td className={['ERROR', 'WARNING'].includes(row.level) ? 'bad' : 'good'}>{row.level || 'DEFAULT'}</td><td>{Number.isFinite(duration) && duration >= 0 ? `${duration} ms` : '—'}</td></tr>;
        })}</tbody></table></div> : <div className="empty">No observations for this workspace in the last 24 hours.</div>}
      </section>
    </>}
  </div>;
}
