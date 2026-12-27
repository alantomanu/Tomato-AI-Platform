/**
 * k6 Load Test: Authentication Flow
 * 
 * Tests the complete authentication workflow including:
 * - Magic link request
 * - Token verification
 * - Protected resource access
 * - Token refresh
 * - Logout
 * 
 * Usage:
 *   k6 run tests/performance/k6/auth-flow.js
 *   k6 run --vus 50 --duration 5m tests/performance/k6/auth-flow.js
 *   k6 run --env PROFILE=stress tests/performance/k6/auth-flow.js
 */

import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter, Trend } from 'k6/metrics';
import {
  API_BASE,
  LOAD_PROFILES,
  THRESHOLDS,
  generateEmail,
  generateCorrelationId,
  createHeaders,
  checkStatus,
  checkJsonResponse,
  extractSessionCookie,
  randomSleep,
} from './common/config.js';

// Custom metrics
const authRequestDuration = new Trend('auth_request_duration', true);
const authVerifyDuration = new Trend('auth_verify_duration', true);
const authRefreshDuration = new Trend('auth_refresh_duration', true);
const authErrors = new Counter('auth_errors');
const successfulAuthFlows = new Counter('successful_auth_flows');

// Test configuration
const PROFILE = __ENV.PROFILE || 'baseline';

export const options = {
  stages: LOAD_PROFILES[PROFILE].stages,
  thresholds: {
    http_req_duration: THRESHOLDS.http_req_duration[PROFILE] || THRESHOLDS.http_req_duration.baseline,
    http_req_failed: THRESHOLDS.http_req_failed[PROFILE] || THRESHOLDS.http_req_failed.baseline,
    auth_request_duration: THRESHOLDS.auth_request_duration,
    auth_verify_duration: THRESHOLDS.auth_verify_duration,
    auth_refresh_duration: THRESHOLDS.auth_refresh_duration,
  },
  tags: {
    test: 'auth-flow',
    profile: PROFILE,
  },
};

export default function () {
  const correlationId = generateCorrelationId();
  const email = generateEmail(__VU, __ITER);
  
  // Step 1: Request Magic Link
  const requestMagicLinkSuccess = requestMagicLink(email, correlationId);
  if (!requestMagicLinkSuccess) {
    authErrors.add(1);
    return;
  }
  
  // Simulate email delivery delay
  sleep(1);
  
  // Step 2: Verify Magic Link (using mock token for load testing)
  const sessionToken = verifyMagicLink(email, correlationId);
  if (!sessionToken) {
    authErrors.add(1);
    return;
  }
  
  // Step 3: Access Protected Resource
  const protectedAccessSuccess = accessProtectedResource(sessionToken, correlationId);
  if (!protectedAccessSuccess) {
    authErrors.add(1);
    return;
  }
  
  // Think time - simulate user activity
  sleep(randomSleep(2, 5));
  
  // Step 4: Refresh Token
  const newSessionToken = refreshToken(sessionToken, correlationId);
  if (!newSessionToken) {
    authErrors.add(1);
    return;
  }
  
  // Think time
  sleep(randomSleep(1, 3));
  
  // Step 5: Logout
  const logoutSuccess = logout(newSessionToken, correlationId);
  if (!logoutSuccess) {
    authErrors.add(1);
    return;
  }
  
  // Full flow succeeded
  successfulAuthFlows.add(1);
  
  // Think time before next iteration
  sleep(randomSleep(1, 3));
}

/**
 * Request magic link for authentication
 */
function requestMagicLink(email, correlationId) {
  const url = `${API_BASE}/auth/magic-link/request`;
  const payload = JSON.stringify({ email });
  const headers = createHeaders(correlationId);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'auth_magic_link_request', operation: 'POST' },
  });
  
  authRequestDuration.add(response.timings.duration);
  
  const success = check(response, {
    'magic link request status 200': (r) => checkStatus(r, 200),
    'magic link request response valid': (r) => checkJsonResponse(r),
    'magic link request fast': (r) => r.timings.duration < 200,
  });
  
  if (!success) {
    console.error(`Magic link request failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Verify magic link token
 */
function verifyMagicLink(email, correlationId) {
  const url = `${API_BASE}/auth/verify`;
  
  // In load testing, we use a special test token
  // In production, this would be the actual token from email
  const payload = JSON.stringify({
    token: `test-token-${email}`,
  });
  const headers = createHeaders(correlationId);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'auth_verify', operation: 'POST' },
  });
  
  authVerifyDuration.add(response.timings.duration);
  
  const success = check(response, {
    'verify status 200': (r) => checkStatus(r, 200),
    'verify response valid': (r) => checkJsonResponse(r),
    'verify sets cookie': (r) => r.headers['Set-Cookie'] !== undefined,
    'verify fast': (r) => r.timings.duration < 300,
  });
  
  if (!success) {
    console.error(`Verification failed: ${response.status} - ${response.body}`);
    return null;
  }
  
  const sessionToken = extractSessionCookie(response);
  if (!sessionToken) {
    console.error('Failed to extract session cookie');
    return null;
  }
  
  return sessionToken;
}

/**
 * Access protected resource to verify authentication
 */
function accessProtectedResource(sessionToken, correlationId) {
  const url = `${API_BASE}/auth/me`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.get(url, {
    headers,
    tags: { endpoint: 'auth_me', operation: 'GET' },
  });
  
  const success = check(response, {
    'protected resource status 200': (r) => checkStatus(r, 200),
    'protected resource response valid': (r) => checkJsonResponse(r),
    'protected resource has user data': (r) => {
      try {
        const data = JSON.parse(r.body);
        return data.email !== undefined;
      } catch (e) {
        return false;
      }
    },
    'protected resource fast': (r) => r.timings.duration < 100,
  });
  
  if (!success) {
    console.error(`Protected resource access failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Refresh authentication token
 */
function refreshToken(sessionToken, correlationId) {
  const url = `${API_BASE}/auth/refresh`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, null, {
    headers,
    tags: { endpoint: 'auth_refresh', operation: 'POST' },
  });
  
  authRefreshDuration.add(response.timings.duration);
  
  const success = check(response, {
    'refresh status 200': (r) => checkStatus(r, 200),
    'refresh response valid': (r) => checkJsonResponse(r),
    'refresh sets new cookie': (r) => r.headers['Set-Cookie'] !== undefined,
    'refresh fast': (r) => r.timings.duration < 100,
  });
  
  if (!success) {
    console.error(`Token refresh failed: ${response.status} - ${response.body}`);
    return null;
  }
  
  const newSessionToken = extractSessionCookie(response);
  if (!newSessionToken) {
    console.error('Failed to extract new session cookie');
    return null;
  }
  
  return newSessionToken;
}

/**
 * Logout and invalidate session
 */
function logout(sessionToken, correlationId) {
  const url = `${API_BASE}/auth/logout`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, null, {
    headers,
    tags: { endpoint: 'auth_logout', operation: 'POST' },
  });
  
  const success = check(response, {
    'logout status 200': (r) => checkStatus(r, 200),
    'logout response valid': (r) => checkJsonResponse(r),
  });
  
  if (!success) {
    console.error(`Logout failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Setup function - runs once before test
 */
export function setup() {
  console.log(`Starting auth flow test with profile: ${PROFILE}`);
  console.log(`Target URL: ${API_BASE}`);
  console.log(`Load profile: ${JSON.stringify(LOAD_PROFILES[PROFILE])}`);
  
  // Health check
  const healthUrl = `${API_BASE.replace(/\/api\/v\d+$/, '')}/health`;
  const healthResponse = http.get(healthUrl);
  
  if (healthResponse.status !== 200) {
    throw new Error(`API health check failed: ${healthResponse.status}`);
  }
  
  console.log('API health check passed');
  
  return {
    startTime: new Date().toISOString(),
  };
}

/**
 * Teardown function - runs once after test
 */
export function teardown(data) {
  console.log(`Test completed. Started at: ${data.startTime}`);
  console.log(`Ended at: ${new Date().toISOString()}`);
}
