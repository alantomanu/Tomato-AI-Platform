/**
 * k6 Load Test: Mixed Workload
 * 
 * Simulates realistic user traffic with a mix of:
 * - Read operations (40%)
 * - Write operations (30%)
 * - Authentication operations (20%)
 * - Async job triggers (10%)
 * 
 * This test validates:
 * - Database contention handling
 * - Mixed read/write performance
 * - Concurrent transaction management
 * - Cache effectiveness
 * 
 * Usage:
 *   k6 run tests/performance/k6/mixed-workload.js
 *   k6 run --vus 100 --duration 15m tests/performance/k6/mixed-workload.js
 *   k6 run --env PROFILE=stress tests/performance/k6/mixed-workload.js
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
  generateUUID,
  createHeaders,
  checkStatus,
  checkJsonResponse,
  extractSessionCookie,
  randomSleep,
} from './common/config.js';

// Custom metrics
const readOperations = new Counter('read_operations');
const writeOperations = new Counter('write_operations');
const authOperations = new Counter('auth_operations');
const asyncJobTriggers = new Counter('async_job_triggers');
const operationErrors = new Counter('operation_errors');

// Test configuration
const PROFILE = __ENV.PROFILE || 'baseline';

export const options = {
  stages: LOAD_PROFILES[PROFILE].stages,
  thresholds: {
    http_req_duration: THRESHOLDS.http_req_duration[PROFILE] || THRESHOLDS.http_req_duration.baseline,
    http_req_failed: THRESHOLDS.http_req_failed[PROFILE] || THRESHOLDS.http_req_failed.baseline,
  },
  tags: {
    test: 'mixed-workload',
    profile: PROFILE,
  },
};

export default function () {
  const correlationId = generateCorrelationId();
  const email = generateEmail(__VU, __ITER);
  
  // Authenticate once per virtual user session
  const sessionToken = authenticate(email, correlationId);
  if (!sessionToken) {
    operationErrors.add(1);
    return;
  }
  
  // Randomly choose operation type based on distribution
  const rand = Math.random();
  
  if (rand < 0.40) {
    // 40% - Read operations
    performReadOperation(sessionToken, correlationId);
  } else if (rand < 0.70) {
    // 30% - Write operations
    performWriteOperation(sessionToken, correlationId);
  } else if (rand < 0.90) {
    // 20% - Authentication operations
    performAuthOperation(correlationId);
  } else {
    // 10% - Async job triggers
    performAsyncJobTrigger(sessionToken, correlationId);
  }
  
  // Think time
  sleep(randomSleep(1, 5));
}

/**
 * Authenticate user
 */
function authenticate(email, correlationId) {
  const url = `${API_BASE}/auth/verify`;
  const payload = JSON.stringify({
    token: `test-token-${email}`,
  });
  const headers = createHeaders(correlationId);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'auth_verify', operation: 'POST', workload_type: 'auth' },
  });
  
  authOperations.add(1);
  
  const success = check(response, {
    'auth status 200': (r) => checkStatus(r, 200),
  });
  
  if (!success) {
    operationErrors.add(1);
    return null;
  }
  
  return extractSessionCookie(response);
}

/**
 * Perform a read operation (GET requests)
 */
function performReadOperation(sessionToken, correlationId) {
  readOperations.add(1);
  
  // Randomly choose read endpoint
  const rand = Math.random();
  
  if (rand < 0.33) {
    // Get user profile
    getUserProfile(sessionToken, correlationId);
  } else if (rand < 0.66) {
    // List platform_user
    listPlatformUser(sessionToken, correlationId);
  } else {
    // Get session details
    getSessionDetails(sessionToken, correlationId);
  }
}

/**
 * Perform a write operation (POST/PUT requests)
 */
function performWriteOperation(sessionToken, correlationId) {
  writeOperations.add(1);
  
  // Randomly choose write endpoint
  const rand = Math.random();
  
  if (rand < 0.40) {
    // Update profile
    updateProfile(sessionToken, correlationId);
  } else if (rand < 0.70) {
    // Create session progress
    createSessionProgress(sessionToken, correlationId);
  } else {
    // Submit question
    submitQuestion(sessionToken, correlationId);
  }
}

/**
 * Perform authentication operation
 */
function performAuthOperation(correlationId) {
  authOperations.add(1);
  
  // Request magic link
  const url = `${API_BASE}/auth/magic-link/request`;
  const payload = JSON.stringify({
    email: generateEmail(__VU, __ITER),
  });
  const headers = createHeaders(correlationId);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'auth_magic_link_request', operation: 'POST', workload_type: 'auth' },
  });
  
  check(response, {
    'magic link request status 200': (r) => checkStatus(r, 200),
  }) || operationErrors.add(1);
}

/**
 * Trigger async job (operations that create events)
 */
function performAsyncJobTrigger(sessionToken, correlationId) {
  asyncJobTriggers.add(1);
  
  // Generate quiz (triggers async AI generation)
  const url = `${API_BASE}/quizzes/generate`;
  const payload = JSON.stringify({
    subject_id: `subject-${generateUUID()}`,
    difficulty: 'intermediate',
    num_questions: 5,
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'quizzes_generate', operation: 'POST', workload_type: 'async' },
  });
  
  check(response, {
    'quiz generate status 201 or 202': (r) => 
      checkStatus(r, 201) || checkStatus(r, 202),
  }) || operationErrors.add(1);
}

/**
 * Get user profile
 */
function getUserProfile(sessionToken, correlationId) {
  const url = `${API_BASE}/auth/me`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.get(url, {
    headers,
    tags: { endpoint: 'auth_me', operation: 'GET', workload_type: 'read' },
  });
  
  check(response, {
    'get profile status 200': (r) => checkStatus(r, 200),
    'get profile fast': (r) => r.timings.duration < 100,
  }) || operationErrors.add(1);
}

/**
 * List platform_user (paginated)
 */
function listPlatformUser(sessionToken, correlationId) {
  const page = Math.floor(Math.random() * 10) + 1;
  const url = `${API_BASE}/platform-users?page=${page}&limit=20`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.get(url, {
    headers,
    tags: { endpoint: 'platform_users_list', operation: 'GET', workload_type: 'read' },
  });
  
  check(response, {
    'list platform_user status 200': (r) => checkStatus(r, 200),
    'list platform_user fast': (r) => r.timings.duration < 200,
  }) || operationErrors.add(1);
}

/**
 * Get session details
 */
function getSessionDetails(sessionToken, correlationId) {
  const sessionId = `session-${generateUUID()}`;
  const url = `${API_BASE}/sessions/${sessionId}`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.get(url, {
    headers,
    tags: { endpoint: 'sessions_get', operation: 'GET', workload_type: 'read' },
  });
  
  // 404 is acceptable here (session might not exist)
  check(response, {
    'get session status 200 or 404': (r) => 
      checkStatus(r, 200) || checkStatus(r, 404),
  }) || operationErrors.add(1);
}

/**
 * Update user profile
 */
function updateProfile(sessionToken, correlationId) {
  const url = `${API_BASE}/profile`;
  const payload = JSON.stringify({
    name: `Test User ${__VU}`,
    preferences: {
      theme: 'dark',
      notifications: true,
    },
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.put(url, payload, {
    headers,
    tags: { endpoint: 'profile_update', operation: 'PUT', workload_type: 'write' },
  });
  
  check(response, {
    'update profile status 200': (r) => checkStatus(r, 200),
    'update profile fast': (r) => r.timings.duration < 200,
  }) || operationErrors.add(1);
}

/**
 * Create session progress
 */
function createSessionProgress(sessionToken, correlationId) {
  const sessionId = `session-${generateUUID()}`;
  const url = `${API_BASE}/sessions/${sessionId}/progress`;
  const payload = JSON.stringify({
    concept_id: `concept-${generateUUID()}`,
    covered: true,
    timestamp: new Date().toISOString(),
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.put(url, payload, {
    headers,
    tags: { endpoint: 'sessions_progress', operation: 'PUT', workload_type: 'write' },
  });
  
  // Accept 200, 201, or 404 (session might not exist)
  check(response, {
    'create progress status acceptable': (r) => 
      checkStatus(r, 200) || checkStatus(r, 201) || checkStatus(r, 404),
  }) || operationErrors.add(1);
}

/**
 * Submit question
 */
function submitQuestion(sessionToken, correlationId) {
  const sessionId = `session-${generateUUID()}`;
  const url = `${API_BASE}/sessions/${sessionId}/questions`;
  const payload = JSON.stringify({
    question_text: `Mixed workload test question ${Date.now()}`,
    concept_id: `concept-${generateUUID()}`,
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'sessions_questions', operation: 'POST', workload_type: 'write' },
  });
  
  // Accept 200, 201, or 404 (session might not exist)
  check(response, {
    'submit question status acceptable': (r) => 
      checkStatus(r, 200) || checkStatus(r, 201) || checkStatus(r, 404),
  }) || operationErrors.add(1);
}

/**
 * Setup function - runs once before test
 */
export function setup() {
  console.log(`Starting mixed workload test with profile: ${PROFILE}`);
  console.log(`Target URL: ${API_BASE}`);
  console.log('Operation distribution:');
  console.log('  - Read operations: 40%');
  console.log('  - Write operations: 30%');
  console.log('  - Auth operations: 20%');
  console.log('  - Async job triggers: 10%');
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
