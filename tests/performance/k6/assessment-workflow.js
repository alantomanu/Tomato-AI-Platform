/**
 * k6 Load Test: Assessment Workflow
 * 
 * Tests the assessment workflow including:
 * - Authentication
 * - Generating a quiz
 * - Submitting quiz answers
 * - Scoring assessment
 * - Calculating readiness
 * 
 * Usage:
 *   k6 run tests/performance/k6/assessment-workflow.js
 *   k6 run --vus 50 --duration 10m tests/performance/k6/assessment-workflow.js
 *   k6 run --env PROFILE=load tests/performance/k6/assessment-workflow.js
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
const quizGenerateDuration = new Trend('quiz_generate_duration', true);
const answerSubmitDuration = new Trend('answer_submit_duration', true);
const assessmentScoreDuration = new Trend('assessment_score_duration', true);
const readinessCalcDuration = new Trend('readiness_calc_duration', true);
const assessmentErrors = new Counter('assessment_errors');
const successfulAssessments = new Counter('successful_assessments');

// Test configuration
const PROFILE = __ENV.PROFILE || 'baseline';
const QUESTIONS_PER_QUIZ = 10;

export const options = {
  stages: LOAD_PROFILES[PROFILE].stages,
  thresholds: {
    http_req_duration: THRESHOLDS.http_req_duration[PROFILE] || THRESHOLDS.http_req_duration.baseline,
    http_req_failed: THRESHOLDS.http_req_failed[PROFILE] || THRESHOLDS.http_req_failed.baseline,
    quiz_generate_duration: ['p(95)<500'],
    answer_submit_duration: ['p(95)<200'],
    assessment_score_duration: ['p(95)<300'],
    readiness_calc_duration: ['p(95)<400'],
  },
  tags: {
    test: 'assessment-workflow',
    profile: PROFILE,
  },
};

export default function () {
  const correlationId = generateCorrelationId();
  const email = generateEmail(__VU, __ITER);
  
  // Step 1: Authenticate
  const sessionToken = authenticate(email, correlationId);
  if (!sessionToken) {
    assessmentErrors.add(1);
    return;
  }
  
  // Step 2: Generate quiz
  const quizId = generateQuiz(sessionToken, correlationId);
  if (!quizId) {
    assessmentErrors.add(1);
    return;
  }
  
  // Think time - user reads questions
  sleep(randomSleep(5, 10));
  
  // Step 3: Submit quiz answers
  const assessmentId = submitQuizAnswers(quizId, sessionToken, correlationId);
  if (!assessmentId) {
    assessmentErrors.add(1);
    return;
  }
  
  // Step 4: Score assessment (may be async, but we check immediately)
  const scoreSuccess = checkAssessmentScore(assessmentId, sessionToken, correlationId);
  if (!scoreSuccess) {
    // Score might be processing async, not necessarily an error
    console.warn(`Assessment score not immediately available: ${assessmentId}`);
  }
  
  // Step 5: Calculate readiness
  const readinessSuccess = calculateReadiness(sessionToken, correlationId);
  if (!readinessSuccess) {
    assessmentErrors.add(1);
    return;
  }
  
  // Full flow succeeded
  successfulAssessments.add(1);
  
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
 * Generate a quiz for assessment
 */
function generateQuiz(sessionToken, correlationId) {
  const url = `${API_BASE}/quizzes/generate`;
  const payload = JSON.stringify({
    subject_id: `subject-${generateUUID()}`,
    difficulty: 'intermediate',
    num_questions: QUESTIONS_PER_QUIZ,
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'quizzes_generate', operation: 'POST' },
  });
  
  quizGenerateDuration.add(response.timings.duration);
  
  const success = check(response, {
    'quiz generate status 201 or 202': (r) => 
      checkStatus(r, 201) || checkStatus(r, 202),
    'quiz generate response valid': (r) => checkJsonResponse(r),
    'quiz generate has id': (r) => {
      try {
        const data = JSON.parse(r.body);
        return data.id !== undefined || data.quiz_id !== undefined;
      } catch (e) {
        return false;
      }
    },
    'quiz generate acceptable time': (r) => r.timings.duration < 500,
  });
  
  if (!success) {
    console.error(`Quiz generation failed: ${response.status} - ${response.body}`);
    return null;
  }
  
  try {
    const data = JSON.parse(response.body);
    return data.id || data.quiz_id;
  } catch (e) {
    console.error(`Failed to parse quiz response: ${e}`);
    return null;
  }
}

/**
 * Submit answers to quiz questions
 */
function submitQuizAnswers(quizId, sessionToken, correlationId) {
  const url = `${API_BASE}/assessments/submit`;
  
  // Generate mock answers
  const answers = [];
  for (let i = 0; i < QUESTIONS_PER_QUIZ; i++) {
    answers.push({
      question_id: `question-${i}`,
      answer: `Answer ${i}`,
      selected_option: Math.floor(Math.random() * 4), // Random option 0-3
    });
  }
  
  const payload = JSON.stringify({
    quiz_id: quizId,
    answers: answers,
    submitted_at: new Date().toISOString(),
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'assessments_submit', operation: 'POST' },
  });
  
  answerSubmitDuration.add(response.timings.duration);
  
  const success = check(response, {
    'assessment submit status 201': (r) => checkStatus(r, 201),
    'assessment submit response valid': (r) => checkJsonResponse(r),
    'assessment submit has id': (r) => {
      try {
        const data = JSON.parse(r.body);
        return data.assessment_id !== undefined || data.id !== undefined;
      } catch (e) {
        return false;
      }
    },
    'assessment submit fast': (r) => r.timings.duration < 200,
  });
  
  if (!success) {
    console.error(`Assessment submission failed: ${response.status} - ${response.body}`);
    return null;
  }
  
  try {
    const data = JSON.parse(response.body);
    return data.assessment_id || data.id;
  } catch (e) {
    console.error(`Failed to parse assessment response: ${e}`);
    return null;
  }
}

/**
 * Check assessment score
 */
function checkAssessmentScore(assessmentId, sessionToken, correlationId) {
  const url = `${API_BASE}/assessments/${assessmentId}`;
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.get(url, {
    headers,
    tags: { endpoint: 'assessments_get', operation: 'GET' },
  });
  
  assessmentScoreDuration.add(response.timings.duration);
  
  const success = check(response, {
    'assessment get status 200': (r) => checkStatus(r, 200),
    'assessment get response valid': (r) => checkJsonResponse(r),
    'assessment get has score': (r) => {
      try {
        const data = JSON.parse(r.body);
        return data.score !== undefined || data.status === 'scored';
      } catch (e) {
        return false;
      }
    },
    'assessment get fast': (r) => r.timings.duration < 300,
  });
  
  if (!success) {
    console.error(`Assessment score check failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Calculate readiness score
 */
function calculateReadiness(sessionToken, correlationId) {
  const url = `${API_BASE}/readiness/calculate`;
  const payload = JSON.stringify({
    platform_user_id: `fsdp-${generateUUID()}`,
  });
  const headers = createHeaders(correlationId, sessionToken);
  
  const response = http.post(url, payload, {
    headers,
    tags: { endpoint: 'readiness_calculate', operation: 'POST' },
  });
  
  readinessCalcDuration.add(response.timings.duration);
  
  const success = check(response, {
    'readiness calc status 200': (r) => checkStatus(r, 200),
    'readiness calc response valid': (r) => checkJsonResponse(r),
    'readiness calc has score': (r) => {
      try {
        const data = JSON.parse(r.body);
        return data.readiness_score !== undefined || data.score !== undefined;
      } catch (e) {
        return false;
      }
    },
    'readiness calc acceptable time': (r) => r.timings.duration < 400,
  });
  
  if (!success) {
    console.error(`Readiness calculation failed: ${response.status} - ${response.body}`);
  }
  
  return success;
}

/**
 * Setup function - runs once before test
 */
export function setup() {
  console.log(`Starting assessment workflow test with profile: ${PROFILE}`);
  console.log(`Target URL: ${API_BASE}`);
  console.log(`Questions per quiz: ${QUESTIONS_PER_QUIZ}`);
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
