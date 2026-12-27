/**
 * Common configuration for k6 performance tests
 */

export const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';
export const API_VERSION = 'v1';
export const API_BASE = `${BASE_URL}/api/${API_VERSION}`;

/**
 * Standard load profiles for reusable scenarios
 */
export const LOAD_PROFILES = {
  smoke: {
    stages: [
      { duration: '30s', target: 5 },   // Ramp up to 5 users
      { duration: '1m', target: 5 },    // Stay at 5 users
      { duration: '30s', target: 0 },   // Ramp down
    ],
  },
  baseline: {
    stages: [
      { duration: '1m', target: 10 },   // Ramp up to 10 users
      { duration: '3m', target: 10 },   // Stay at 10 users
      { duration: '1m', target: 0 },    // Ramp down
    ],
  },
  load: {
    stages: [
      { duration: '2m', target: 50 },   // Ramp up to 50 users
      { duration: '5m', target: 50 },   // Stay at 50 users
      { duration: '2m', target: 0 },    // Ramp down
    ],
  },
  stress: {
    stages: [
      { duration: '2m', target: 100 },  // Ramp up to 100 users
      { duration: '5m', target: 100 },  // Stay at 100 users
      { duration: '2m', target: 200 },  // Spike to 200 users
      { duration: '3m', target: 200 },  // Stay at 200 users
      { duration: '2m', target: 0 },    // Ramp down
    ],
  },
  spike: {
    stages: [
      { duration: '1m', target: 50 },   // Baseline
      { duration: '30s', target: 500 }, // Spike
      { duration: '3m', target: 50 },   // Recovery
      { duration: '1m', target: 0 },    // Ramp down
    ],
  },
  soak: {
    stages: [
      { duration: '5m', target: 100 },  // Ramp up to 100 users
      { duration: '4h', target: 100 },  // Stay at 100 users for 4 hours
      { duration: '5m', target: 0 },    // Ramp down
    ],
  },
};

/**
 * Performance thresholds
 */
export const THRESHOLDS = {
  // API response time thresholds
  http_req_duration: {
    baseline: ['p(95)<300', 'p(99)<800'],
    load: ['p(95)<500', 'p(99)<1500'],
    stress: ['p(95)<800', 'p(99)<2000'],
  },
  
  // Error rate thresholds
  http_req_failed: {
    baseline: ['rate<0.001'],  // < 0.1%
    load: ['rate<0.01'],       // < 1%
    stress: ['rate<0.02'],     // < 2%
  },
  
  // Request rate thresholds
  http_reqs: {
    baseline: ['rate>10'],     // > 10 RPS
    load: ['rate>50'],         // > 50 RPS
    stress: ['rate>100'],      // > 100 RPS
  },
  
  // Specific endpoint thresholds
  auth_request_duration: ['p(95)<200'],
  auth_verify_duration: ['p(95)<300'],
  auth_refresh_duration: ['p(95)<100'],
  session_create_duration: ['p(95)<200'],
  session_update_duration: ['p(95)<150'],
};

/**
 * Test data generation helpers
 */
export function generateEmail(vu, iter) {
  return `perf-test-${vu}-${iter}-${Date.now()}@example.com`;
}

export function generateUUID() {
  return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
    const r = Math.random() * 16 | 0;
    const v = c === 'x' ? r : (r & 0x3 | 0x8);
    return v.toString(16);
  });
}

export function generateCorrelationId() {
  return `load-test-${generateUUID()}`;
}

/**
 * Standard check functions
 */
export function checkStatus(response, expectedStatus) {
  return response.status === expectedStatus;
}

export function checkResponseTime(response, maxMs) {
  return response.timings.duration < maxMs;
}

export function checkJsonResponse(response) {
  try {
    JSON.parse(response.body);
    return true;
  } catch (e) {
    return false;
  }
}

/**
 * Standard tags for grouping metrics
 */
export function createTags(endpoint, operation) {
  return {
    endpoint: endpoint,
    operation: operation,
  };
}

/**
 * Extract cookies from response
 */
export function extractSessionCookie(response) {
  const setCookieHeader = response.headers['Set-Cookie'];
  if (!setCookieHeader) {
    return null;
  }
  
  const cookies = Array.isArray(setCookieHeader) ? setCookieHeader : [setCookieHeader];
  const sessionCookie = cookies.find(cookie => cookie.startsWith('session='));
  
  if (!sessionCookie) {
    return null;
  }
  
  return sessionCookie.split(';')[0].split('=')[1];
}

/**
 * Create standard HTTP headers
 */
export function createHeaders(correlationId, sessionToken) {
  const headers = {
    'Content-Type': 'application/json',
    'X-Correlation-ID': correlationId || generateCorrelationId(),
  };
  
  if (sessionToken) {
    headers['Cookie'] = `session=${sessionToken}`;
  }
  
  return headers;
}

/**
 * Sleep with random jitter
 */
export function randomSleep(minSeconds, maxSeconds) {
  const sleepTime = minSeconds + Math.random() * (maxSeconds - minSeconds);
  return sleepTime;
}
