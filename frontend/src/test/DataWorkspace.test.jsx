import React from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import DataWorkspace from '../features/data-sources/DataWorkspace';

function setup(overrides = {}) {
  const props = { sources: [], request: vi.fn(), reload: vi.fn(), onUploadReady: vi.fn(), onSelectSource: vi.fn(), ...overrides };
  return { ...render(<DataWorkspace {...props} />), props, user: userEvent.setup() };
}

describe('data source workspace', () => {
  it('tests a PostgreSQL connection and displays a failed result', async () => {
    const request = vi.fn().mockResolvedValue({success: false, error_message: 'Connection refused'});
    const { user } = setup({request});
    await user.click(screen.getByRole('tab', {name: /connect database/i}));
    await user.type(screen.getByLabelText('Host'), 'db.example.com');
    await user.type(screen.getByLabelText('Database name'), 'sales');
    await user.type(screen.getByLabelText('Username'), 'reader');
    await user.type(screen.getByLabelText('Password'), 'secret');
    await user.click(screen.getByRole('button', {name: /test connection/i}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Connection refused');
    expect(JSON.parse(request.mock.calls[0][1].body).connection_config).toMatchObject({host:'db.example.com', port:5432, database:'sales'});
  });

  it('uploads a selected CSV as multipart data and passes the session onwards', async () => {
    const request = vi.fn().mockResolvedValue({session_id:'session-1', row_count:2});
    const { user, container, props } = setup({request});
    await user.click(screen.getByRole('tab', {name: /upload file/i}));
    const file = new File(['month,revenue\nJan,10'], 'sales.csv', {type:'text/csv'});
    await user.upload(container.querySelector('input[type=file]'), file);
    await user.click(screen.getByRole('button', {name:/upload and analyze/i}));
    await waitFor(() => expect(props.onUploadReady).toHaveBeenCalledWith(expect.objectContaining({session_id:'session-1', filename:'sales.csv'})));
    expect(request.mock.calls[0][1].body.get('file')).toBe(file);
  });

  it('rejects an unsupported dropped file', async () => {
    const { user, container } = setup();
    await user.click(screen.getByRole('tab', {name: /upload file/i}));
    fireEvent.drop(container.querySelector('.dropzone'), {dataTransfer:{files:[new File(['x'], 'data.pdf')]}});
    expect(screen.getByRole('alert')).toHaveTextContent('Choose a CSV or .xlsx file');
    expect(screen.getByRole('button', {name:/upload and analyze/i})).toBeDisabled();
  });

  it('discovers tables and selects a connected source', async () => {
    const source = {id:'db-1', name:'Sales', is_active:true, table_count:1};
    const request = vi.fn().mockResolvedValue({schema:{tables:{orders:{columns:[{name:'id'}]}}}});
    const { user, props } = setup({sources:[source], request});
    await user.click(screen.getByRole('button', {name:/discover tables/i}));
    expect(await screen.findByText('orders')).toBeInTheDocument();
    await user.click(screen.getByRole('button', {name:/ask about this source/i}));
    expect(props.onSelectSource).toHaveBeenCalledWith('db-1');
  });
});
