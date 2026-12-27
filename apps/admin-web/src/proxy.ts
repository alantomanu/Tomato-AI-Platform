import type { NextRequest } from 'next/server';
import { NextResponse } from 'next/server';

import { buildAdminContentSecurityPolicy } from '@/lib/adminContentSecurityPolicy';

/**
 * Node.js runtime (Next 16 proxy): CSP including runtime-configurable media-src for audit recordings.
 */
export function proxy(_request: NextRequest) {
  const response = NextResponse.next();
  response.headers.set('Content-Security-Policy', buildAdminContentSecurityPolicy());
  return response;
}

export const config = {
  matcher: [
    // Next.js docs: exclude `_next/static`, optimizer, and common static files.
    "/((?!_next/static|_next/image|favicon.ico|.*\\.(?:svg|png|jpg|jpeg|gif|webp|ico)$).*)",
  ],
};
