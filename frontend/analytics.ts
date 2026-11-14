export type AnalyticsPayload = {
  event_type: 'node_click' | 'connection_click' | 'source_click' | 'filter_apply' | 'search_query';
  entity_slug?: string;
  connection_slug?: string;
  search_term?: string;
  path?: string;
  locale?: string;
  metadata?: Record<string, string | boolean | number>;
};

export function trackEvent(payload: AnalyticsPayload): void {
  const endpoint = '/api/v1/analytics/event';
  const body = JSON.stringify({
    ...payload,
    path: payload.path ?? location.pathname,
    locale: payload.locale ?? (document.documentElement.dataset.locale || 'en'),
  });
  try {
    if (typeof navigator.sendBeacon === 'function') {
      const blob = new Blob([body], { type: 'application/json' });
      if (navigator.sendBeacon(endpoint, blob)) return;
    }
    void fetch(endpoint, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body,
      keepalive: true,
    });
  } catch {
    // Analytics beacons must never block interactive navigation.
  }
}
