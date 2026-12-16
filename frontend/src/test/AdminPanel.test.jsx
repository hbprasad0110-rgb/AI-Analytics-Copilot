import React from 'react';
import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { expect, it, vi } from 'vitest';
import AdminPanel from '../features/admin/AdminPanel';

it('displays workspace metrics, members and service health', async () => {
  const refresh = vi.fn();
  render(<AdminPanel loading={false} onRefresh={refresh} data={{
    workspace:{organization:{name:'Example'}, users:[{id:'1',email:'owner@example.com',role:'owner'}],audit_logs:[]},
    metrics:{total_queries_today:3,success_rate_7d:95.5},
    health:{checks:[{service:'database',status:'ok'}]},
  }}/>);
  expect(screen.getByText('Example')).toBeInTheDocument();
  expect(screen.getByText('owner@example.com')).toBeInTheDocument();
  expect(screen.getByText('95.5%')).toBeInTheDocument();
  expect(screen.getByText('database')).toBeInTheDocument();
  await userEvent.setup().click(screen.getByRole('button',{name:'Refresh'}));
  expect(refresh).toHaveBeenCalledOnce();
});
