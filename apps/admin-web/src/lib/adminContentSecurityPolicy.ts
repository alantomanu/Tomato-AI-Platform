/**
 * CSP for the admin app. Built at request time (via `proxy.ts`) so `media-src`
 * can include deployment-specific recording origins without rebuilding the image.
 *
 * Server-only env (read when `next start` / proxy runs, not baked into the client bundle):
 * `ADMIN_WEB_CSP_MEDIA_SRC_EXTRA` — comma-separated origins allowed for `<video>` / audio, e.g.
 * `https://my-bucket.s3.us-east-1.amazonaws.com,https://cdn.example.com`
 *
 * `ADMIN_WEB_AWS_S3_MEDIA_REGION` — when presigned media URLs use AWS S3 path-style or
 * virtual-hosted endpoints (`s3.<region>.amazonaws.com`, `<bucket>.s3.<region>.amazonaws.com`), set
 * the bucket region (e.g. `us-east-1`) so optional `<video>` / audio elements can load from those hosts.
 */
function awsS3MediaSrcOrigins(region: string): string[] {
  const r = region.trim();
  if (!r) {
    return [];
  }
  return [
    `https://s3.${r}.amazonaws.com`,
    `https://*.s3.${r}.amazonaws.com`,
    `https://s3.dualstack.${r}.amazonaws.com`,
    `https://*.s3.dualstack.${r}.amazonaws.com`,
  ];
}

export function buildAdminContentSecurityPolicy(): string {
  const extraMedia =
    process.env.ADMIN_WEB_CSP_MEDIA_SRC_EXTRA?.split(',')
      .map((s) => s.trim())
      .filter(Boolean) ?? [];

  const awsRegion = process.env.ADMIN_WEB_AWS_S3_MEDIA_REGION?.trim() ?? '';
  const awsS3Media = awsS3MediaSrcOrigins(awsRegion);

  const mediaSrc = [
    'media-src',
    "'self'",
    'blob:',
    ...extraMedia,
    ...awsS3Media,
  ].join(' ');

  return [
    "default-src 'self'",
    "script-src 'self' 'unsafe-eval' 'unsafe-inline'",
    "style-src 'self' 'unsafe-inline'",
    "img-src 'self' data: blob:",
    "font-src 'self' data:",
    mediaSrc,
    "connect-src 'self' http://localhost:* https://localhost:*",
    // Document previews may embed PDFs from same-origin blob: URLs after fetch().
    "frame-src 'self' blob:",
    "object-src 'self' blob:",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join('; ');
}
