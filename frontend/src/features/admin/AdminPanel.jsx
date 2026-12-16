import React, { useState } from 'react';
import MonitoringPanel from './MonitoringPanel';

export default function AdminPanel({ data, loading, onRefresh }) {
  const [tab, setTab] = useState('workspace');
  const workspace = data.workspace || {};
  const metrics = data.metrics || {};
  const checks = data.health?.checks || [];
  const members = workspace.users || [];
  const logs = workspace.audit_logs || [];
  const rate = Number(metrics.success_rate_7d);

  return <>
    <div className="heading"><div><h1>Administration</h1><p>Workspace activity, members, and service health.</p></div><button className="secondary" onClick={onRefresh} disabled={loading}>Refresh</button></div>
    <div className="source-tabs" role="tablist" aria-label="Administration sections">
      <button role="tab" aria-selected={tab === 'workspace'} onClick={() => setTab('workspace')}>Workspace</button>
      <button role="tab" aria-selected={tab === 'monitoring'} onClick={() => setTab('monitoring')}>AI monitoring</button>
    </div>
    {tab === 'monitoring' ? <MonitoringPanel /> : <>
    <div className="metrics">
      {[['Workspace', workspace.organization?.name || '—'], ['Members', members.length], ['Queries today', metrics.total_queries_today ?? '—'], ['Success rate, 7 days', Number.isFinite(rate) ? `${rate.toFixed(1)}%` : '—']].map(([label,value]) => <div className="metric" key={label}><span>{label}</span><strong>{value}</strong></div>)}
    </div>
    <section className="panel"><h2>Workspace members</h2><div className="table-wrap"><table><thead><tr><th>Email</th><th>Role</th><th>Joined</th></tr></thead><tbody>{members.map(member=><tr key={member.id}><td>{member.email}</td><td>{member.role}</td><td>{member.created_at ? new Date(member.created_at).toLocaleDateString() : '—'}</td></tr>)}</tbody></table></div>{!loading&&!members.length&&<div className="empty">No members found.</div>}</section>
    <div className="two"><section className="panel"><h2>System health</h2>{checks.map((check,index)=><div className="query" key={`${check.service}-${index}`}><span>{check.service.replaceAll('_',' ')}</span><span className={check.status==='ok'?'good':'bad'}>{check.status}</span></div>)}{!loading&&!checks.length&&<div className="empty">No health checks available.</div>}</section><section className="panel"><h2>Recent activity</h2>{logs.slice(0,8).map(log=><div className="query" key={log.id}><span>{log.action}</span><span>{log.created_at ? new Date(log.created_at).toLocaleDateString() : '—'}</span></div>)}{!loading&&!logs.length&&<div className="empty">No activity yet.</div>}</section></div>
    </>}
  </>;
}
