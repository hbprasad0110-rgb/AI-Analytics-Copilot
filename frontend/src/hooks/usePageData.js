import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchPage } from '../api/client';

export function usePageData(page) {
  const [data, setData] = useState({});
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const currentRequest = useRef(null);

  const load = useCallback(async () => {
    currentRequest.current?.abort();
    const controller = new AbortController();
    currentRequest.current = controller;
    setError('');
    setLoading(true);
    try {
      const result = await fetchPage(page, controller.signal);
      if (!controller.signal.aborted) setData(result);
    } catch (err) {
      if (!controller.signal.aborted) setError(err.message);
    } finally {
      if (!controller.signal.aborted) setLoading(false);
    }
  }, [page]);

  useEffect(() => {
    setData({});
    load();
    return () => currentRequest.current?.abort();
  }, [load]);

  return { data, error, setError, loading, load };
}
