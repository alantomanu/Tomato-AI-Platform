/**
 * k6 Load Test: Teaching Session Workflow
 * 
 * Tests the teaching session workflow including:
 * - Authentication
 * - Starting a teaching session
 * - Marking concepts as covered
 * - Submitting questions
 * - Completing session
 * 
 * Usage:
 *   k6 run tests/performance/k6/session-workflow.js
 *   k6 run --vus 100 --duration 10m tests/performance/k6/session-workflow.js
 *   k6 run --env PROFILE=stress tests/performance/k6/session-workflow.js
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
const sessionCreateDuration = new Trend('session_create_duration', true);
const sessionUpdateDuration = new Trend('session_update_duration', true);
const sessionCompleteDuration = new Trend('session_complete_duration', true);
const sessionErrors = new Counter('session_errors');
const successfulSessions = new Counter('successful_sessions');
const conceptsCovered = new Counter('concepts_covered');

// Test configuration
const PROFILE = __ENV.PROFILE || 'baseline';
const CONCEPTS_PER_SESSION = 10;
const QUESTIONS_PER_SESSION = 3;

export const options = {
  stages: LOAD_PROFILES[PROFILE].stages,
  thresholds: {
    http_req_duration: THRESHOLDS.http_req_duration[PROFILE] || THRESHOLDS.http_req_duration.baseline,
    http_req_failed: THRESHOLDS.http_req_failed[PROFILE] || THRESHOLDS.http_req_failed.baseline,
    session_create_duration: THRESHOLDS.session_create_duration,
    session_update_duration: THRESHOLDS.session_update_duration,
  },
  tags: {
    test: 'session-workflow',
    profile: PROFILE,
  },
};

export default function () {
  const correlationId = generateCorrelationId();
  const email = generateEmail(__VU, __ITER);
  
  // Step 1: Authenticate
  const sessionToken = authenticate(email, correlationId);
  if (!sessionToken) {
    sessionErrors.add(1);
    return;
  }
  
  // Step 2: Start teaching session
  const sessionId = startTeachingSession(sessionToken, correlationId);
  if (!sessionId) {
    sessionErrors.add(1);
    return;
  }
  
  // Step 3: Mark concepts as covered
  for (let i = 0; i < CONCEPTS_PER_SESSION; i++) {
    const success = markConceptCovered(sessionId, i, sessionToken, correlationId);
    if (!success) {
      sessionErrors.add(1);
      return;
    }
    conceptsCovered.add(1);
    
    // Think time between concepts
    sleep(randomSleep(2, 5));
  }
  
  // Step 4: Submit questions during session
  for (let i = 0; i < QUESTIONS_PER_SESSION; i++) {
    const success = submitQuestion(sessionId, sessionToken, correlationId);
    if (!success) {
      sessionErrors.add(1);
      // Continue even if question submission fails
    }
    
    // Think time
    sleep(randomSleep(1, 3));
  }
  
  // Step 5: Complete session
  const completeSuccess = completeSession(sessionId, sessionToken, correlationId);
  if (!completeSuccess) {
    sessionErrors.add(1);
    return;
  }
  
  // Full flow succeeded
  successfulSessions.add(1);
  
  // Think time before next iteration
  sleep(randomSleep(2, 5));
}

/**
 * Authenticate user (simplified for load testing)
 */
function authenticate(email, correlationId) {
  const url = `${API_BASE}/auth/verify`;
  const payload = JSON.stringify({
    token: `test-token-${email}`,
  });
  const headers = createHeaders(correlationId);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'auth_verify', operation: 'POST' },
  });
  
  const success = check(response, {
    'auth status 200': (r) => checkStatus(r, 200),
  });
  
  if (!success) {
    console.error(`Authentication failed: ${response.status}`);
    return null;
  }
  
  return extractSessionCookie(response);
}

/**
 * Start a new teaching session
 */
function startTeachingSession(sessionToken, correlationId) {
  const url = `${API_BASE}/sessions`;
  const payload = JSON.stringify({
    course_id: `course-${generateUUID()}`,
    platform_user_id: `fsdp-${generateUUID()}`,
    subject_id: `subject-${generateUUID()}`,
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'sessions_create', operation: 'POST' },
  });
  
  sessionCreateDuration.add(response.timings.duration);
  
  const success = check(response, {
    'session create status 201': (r) => checkStatus(r, 201),
    'session create response valid': (r) => checkJsonResponse(r),
    'session create has id': (r) => {
      try {
        const data = JSON.parse(r.body);
        return data.id !== undefined;
      } catch (e) {
        return false;
      }
    },
    'session create fast': (r) => r.timings.duration < 200,
  });
  
  if (!success) {
    console.error(`Session creation failed: ${response.status} - ${response.body}`);
    return null;
  }
  
  try {
    const data = JSON.parse(response.body);
    return data.id;
  } catch (e) {
    console.error(`Failed to parse session response: ${e}`);
    return null;
  }
}

/**
 * Mark a concept as covered in the session
 */
function markConceptCovered(sessionId, conceptIndex, sessionToken, correlationId) {
  const url = `${API_BASE}/sessions/${sessionId}/progress`;
  const payload = JSON.stringify({
    concept_id: `concept-${generateUUID()}`,
    concept_index: conceptIndex,
    covered: true,
    timestamp: new Date().toISOString(),
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.put(url, payload, {
    headers,
    tags: { endpoint: 'sessions_progress', operation: 'PUT' },
  });
  
  sessionUpdateDuration.add(response.timings.duration);
  
  const success = check(response, {
    'progress update status 200': (r) => checkStatus(r, 200),
    'progress update response valid': (r) => checkJsonResponse(r),
    'progress update fast': (r) => r.timings.duration < 150,
  });
  
  if (!success) {
    console.error(`Progress update failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Submit a question during the session
 */
function submitQuestion(sessionId, sessionToken, correlationId) {
  const url = `${API_BASE}/sessions/${sessionId}/questions`;
  const payload = JSON.stringify({
    question_text: `Performance test question ${Date.now()}`,
    concept_id: `concept-${generateUUID()}`,
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'sessions_questions', operation: 'POST' },
  });
  
  const success = check(response, {
    'question submit status 201 or 200': (r) => 
      checkStatus(r, 201) || checkStatus(r, 200),
    'question submit response valid': (r) => checkJsonResponse(r),
  });
  
  if (!success) {
    console.error(`Question submission failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Complete the teaching session
 */
function completeSession(sessionId, sessionToken, correlationId) {
  const url = `${API_BASE}/sessions/${sessionId}/complete`;
  const payload = JSON.stringify({
    completed_at: new Date().toISOString(),
    notes: 'Performance test session completed',
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.put(url, payload, {
    headers,
    tags: { endpoint: 'sessions_complete', operation: 'PUT' },
  });
  
  sessionCompleteDuration.add(response.timings.duration);
  
  const success = check(response, {
    'session complete status 200': (r) => checkStatus(r, 200),
    'session complete response valid': (r) => checkJsonResponse(r),
    'session complete fast': (r) => r.timings.duration < 300,
  });
  
  if (!success) {
    console.error(`Session completion failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Setup function - runs once before test
 */
export function setup() {
  console.log(`Starting session workflow test with profile: ${PROFILE}`);
  console.log(`Target URL: ${API_BASE}`);
  console.log(`Concepts per session: ${CONCEPTS_PER_SESSION}`);
  console.log(`Questions per session: ${QUESTIONS_PER_SESSION}`);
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
