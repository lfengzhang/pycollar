import { afterEach } from 'vitest';
import { cleanup } from '@testing-library/react';

// antd and ECharts touch browser APIs that jsdom does not implement.
if (!window.matchMedia) {
  window.matchMedia = query => ({
    matches: false,
    media: query,
    onchange: null,
    addListener() {},
    removeListener() {},
    addEventListener() {},
    removeEventListener() {},
    dispatchEvent() { return false; },
  });
}

class ObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
  takeRecords() { return []; }
}

window.ResizeObserver ||= ObserverMock;
window.IntersectionObserver ||= ObserverMock;

afterEach(() => cleanup());
