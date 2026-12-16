const API_BASE = import.meta.env.VITE_API_URL || '/api';

export async function request(path, options = {}) {
  const headers = {
    ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }),
    ...options.headers,
  };
  const response = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (!response.ok) {
    const body = await response.text();
    let message = body;
    try {
      message = JSON.parse(body).detail || body;
    } catch {
      // The API may return plain text instead of JSON.
    }
    throw new Error(typeof message === 'string' ? message : JSON.stringify(message));
  }
  return response.json();
}

const PAGE_ENDPOINTS = {
  Ask: '/data-sources',
  History: '/history?limit=200',
  Reports: '/reports',
  'Data Sources': '/data-sources',
  Settings: '/admin/workspace',
};

export async function fetchPage(page, signal) {
  if (page === 'Admin') {
    const [workspace, metrics, health] = await Promise.all(
      ['/admin/workspace', '/admin/metrics', '/admin/system-health']
        .map(path => request(path, { signal })),
    );
    return { workspace, metrics, health };
  }
  if (page === 'Dashboard') {
    const [k, t, p, h] = await Promise.all(
      ['/dashboard/kpis', '/dashboard/revenue_trend', '/dashboard/top_products', '/history?limit=5']
        .map(path => request(path, { signal })),
    );
    return { k, t, p, h };
  }
  if (!PAGE_ENDPOINTS[page]) throw new Error(`Unknown page: ${page}`);
  return request(PAGE_ENDPOINTS[page], { signal });
}
