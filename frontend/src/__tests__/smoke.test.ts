import { describe, expect, it } from 'vitest';

describe('ReportGenie frontend helpers', () => {
  it('formats API base path consistently', () => {
    const base = '/api/v1';
    expect(`${base}/reports`).toBe('/api/v1/reports');
  });
});
