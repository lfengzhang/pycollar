import { useEffect, useState } from 'react';
import axios from '../utils/api.js';

// Provider availability is decided by the backend, which knows the host platform.
export function useDataProviders() {
  const [providers, setProviders] = useState({});
  useEffect(() => {
    const controller = new AbortController();
    axios.get('/api/data/providers', { signal: controller.signal })
      .then(({ data }) => setProviders(data || {}))
      .catch(error => { if (!axios.isCancel(error)) setProviders({}); });
    return () => controller.abort();
  }, []);
  return providers;
}
