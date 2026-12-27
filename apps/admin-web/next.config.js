const createNextIntlPlugin = require("next-intl/plugin");

const withNextIntl = createNextIntlPlugin("./src/i18n/request.ts");

/** @type {import('next').NextConfig} */
const nextConfig = {
  reactStrictMode: true,
  transpilePackages: ['@fsdp/design-tokens', '@fsdp/web-config', '@fsdp/ui'],
  allowedDevOrigins: ['127.0.0.1'],
  // Keep OpenTelemetry on native Node resolution (avoids broken / silent trace export when bundled).
  serverExternalPackages: [
    '@opentelemetry/api',
    '@opentelemetry/core',
    '@opentelemetry/exporter-trace-otlp-http',
    '@opentelemetry/otlp-exporter-base',
    '@opentelemetry/resources',
    '@opentelemetry/sdk-trace-base',
    '@opentelemetry/sdk-trace-node',
  ],

  async redirects() {
    return [
      {
        source: '/login',
        destination: '/',
        permanent: false,
      },
      {
        source: '/auth/:path*',
        destination: '/',
        permanent: false,
      },
      {
        source: '/api-applications',
        destination: '/',
        permanent: false,
      },
      {
        source: '/api-applications/:path*',
        destination: '/',
        permanent: false,
      },
      {
        source: '/applications/:path*',
        destination: '/',
        permanent: false,
      },
    ];
  },

  // Security headers
  async headers() {
    return [
      {
        // Apply security headers to all routes
        source: '/:path*',
        headers: [
          {
            key: 'X-DNS-Prefetch-Control',
            value: 'on'
          },
          {
            key: 'Strict-Transport-Security',
            value: 'max-age=31536000; includeSubDomains'
          },
          {
            key: 'X-Frame-Options',
            value: 'DENY'
          },
          {
            key: 'X-Content-Type-Options',
            value: 'nosniff'
          },
          {
            key: 'X-XSS-Protection',
            value: '1; mode=block'
          },
          {
            key: 'Referrer-Policy',
            value: 'strict-origin-when-cross-origin'
          },
          {
            key: 'Permissions-Policy',
            value: 'camera=(), microphone=(), geolocation=()'
          },
          // Content-Security-Policy is set in src/proxy.ts so media-src can use runtime env (ADMIN_WEB_CSP_MEDIA_SRC_EXTRA).
        ],
      },
    ];
  },
};

module.exports = withNextIntl(nextConfig);
