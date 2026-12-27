import { afterEach, describe, expect, it, vi } from 'vitest';

import { buildAdminContentSecurityPolicy } from './adminContentSecurityPolicy';

describe('buildAdminContentSecurityPolicy', () => {
  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it('includes default media-src', () => {
    const csp = buildAdminContentSecurityPolicy();
    expect(csp).toContain("media-src 'self' blob:");
    expect(csp).toContain("default-src 'self'");
  });

  it('appends ADMIN_WEB_CSP_MEDIA_SRC_EXTRA origins', () => {
    vi.stubEnv(
      'ADMIN_WEB_CSP_MEDIA_SRC_EXTRA',
      'https://bucket.s3.us-east-1.amazonaws.com, https://cdn.example.com ',
    );
    const csp = buildAdminContentSecurityPolicy();
    expect(csp).toContain('https://bucket.s3.us-east-1.amazonaws.com');
    expect(csp).toContain('https://cdn.example.com');
  });

  it('adds AWS S3 media-src hosts when ADMIN_WEB_AWS_S3_MEDIA_REGION is set', () => {
    vi.stubEnv('ADMIN_WEB_AWS_S3_MEDIA_REGION', 'us-east-1');
    const csp = buildAdminContentSecurityPolicy();
    expect(csp).toContain('media-src');
    expect(csp).toContain('https://s3.us-east-1.amazonaws.com');
    expect(csp).toContain('https://*.s3.us-east-1.amazonaws.com');
  });
});
