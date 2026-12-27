#!/usr/bin/env bash
#
# Run k6 performance tests for the full-stack developer platform
#
# Usage:
#   ./run-k6-tests.sh [options]
#
# Options:
#   --profile <profile>   Load profile: smoke, baseline, load, stress, spike, soak (default: baseline)
#   --test <test>         Specific test: auth, session, assessment, mixed (default: all)
#   --output <path>       Output directory for results (default: ./results)
#   --ci                  Run in CI mode (shorter duration, stricter thresholds)
#   --help                Show this help message

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
K6_DIR="${SCRIPT_DIR}/k6"
RESULTS_DIR="${SCRIPT_DIR}/results"
BASE_URL="${BASE_URL:-http://localhost:8000}"
PROFILE="${PROFILE:-baseline}"
CI_MODE=false

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Parse arguments
while [[ $# -gt 0 ]]; do
  case $1 in
    --profile)
      PROFILE="$2"
      shift 2
      ;;
    --test)
      SPECIFIC_TEST="$2"
      shift 2
      ;;
    --output)
      RESULTS_DIR="$2"
      shift 2
      ;;
    --ci)
      CI_MODE=true
      shift
      ;;
    --help)
      echo "Usage: $0 [options]"
      echo ""
      echo "Options:"
      echo "  --profile <profile>   Load profile: smoke, baseline, load, stress, spike, soak"
      echo "  --test <test>         Specific test: auth, session, assessment, mixed"
      echo "  --output <path>       Output directory for results"
      echo "  --ci                  Run in CI mode"
      echo "  --help                Show this help message"
      exit 0
      ;;
    *)
      echo -e "${RED}Unknown option: $1${NC}"
      exit 1
      ;;
  esac
done

# Create results directory
mkdir -p "${RESULTS_DIR}"

# Timestamp for this run
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RUN_DIR="${RESULTS_DIR}/${TIMESTAMP}"
mkdir -p "${RUN_DIR}"

echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}  Full Stack Developer Platform - k6 Performance Tests${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "${BLUE}Configuration:${NC}"
echo -e "  Base URL:     ${GREEN}${BASE_URL}${NC}"
echo -e "  Profile:      ${GREEN}${PROFILE}${NC}"
echo -e "  CI Mode:      ${GREEN}${CI_MODE}${NC}"
echo -e "  Results Dir:  ${GREEN}${RUN_DIR}${NC}"
echo ""

# Check if k6 is installed
if ! command -v k6 &> /dev/null; then
  echo -e "${RED}Error: k6 is not installed${NC}"
  echo "Install k6: https://k6.io/docs/getting-started/installation/"
  exit 1
fi

# Check if API is available
echo -e "${BLUE}Checking API health...${NC}"
if ! curl -sf "${BASE_URL}/health" > /dev/null; then
  echo -e "${RED}Error: API is not available at ${BASE_URL}${NC}"
  echo "Please start the API server before running tests"
  exit 1
fi
echo -e "${GREEN}✓ API is healthy${NC}"
echo ""

# Define test suites
declare -A TESTS=(
  ["auth"]="${K6_DIR}/auth-flow.js"
  ["session"]="${K6_DIR}/session-workflow.js"
  ["assessment"]="${K6_DIR}/assessment-workflow.js"
  ["mixed"]="${K6_DIR}/mixed-workload.js"
)

# Determine which tests to run
if [[ -n "${SPECIFIC_TEST:-}" ]]; then
  if [[ -z "${TESTS[$SPECIFIC_TEST]:-}" ]]; then
    echo -e "${RED}Error: Unknown test '${SPECIFIC_TEST}'${NC}"
    echo "Available tests: ${!TESTS[@]}"
    exit 1
  fi
  TESTS_TO_RUN=("$SPECIFIC_TEST")
else
  TESTS_TO_RUN=("${!TESTS[@]}")
fi

# Run tests
FAILED_TESTS=()
PASSED_TESTS=()

for test_name in "${TESTS_TO_RUN[@]}"; do
  test_file="${TESTS[$test_name]}"
  
  echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo -e "${BLUE}  Running test: ${test_name}${NC}"
  echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
  echo ""
  
  # Set k6 options
  K6_OPTIONS=(
    "-e" "BASE_URL=${BASE_URL}"
    "-e" "PROFILE=${PROFILE}"
    "--out" "json=${RUN_DIR}/${test_name}.json"
    "--summary-export=${RUN_DIR}/${test_name}-summary.json"
  )
  
  if [[ "${CI_MODE}" == "true" ]]; then
    K6_OPTIONS+=("-e" "CI_MODE=true")
  fi
  
  # Run k6 test
  if k6 run "${K6_OPTIONS[@]}" "${test_file}" | tee "${RUN_DIR}/${test_name}.log"; then
    echo -e "${GREEN}✓ Test passed: ${test_name}${NC}"
    PASSED_TESTS+=("$test_name")
  else
    echo -e "${RED}✗ Test failed: ${test_name}${NC}"
    FAILED_TESTS+=("$test_name")
  fi
  
  echo ""
done

# Generate summary report
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${BLUE}  Test Summary${NC}"
echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""
echo -e "Total Tests:   ${#TESTS_TO_RUN[@]}"
echo -e "${GREEN}Passed:        ${#PASSED_TESTS[@]}${NC}"
echo -e "${RED}Failed:        ${#FAILED_TESTS[@]}${NC}"
echo ""

if [[ ${#PASSED_TESTS[@]} -gt 0 ]]; then
  echo -e "${GREEN}Passed tests:${NC}"
  for test in "${PASSED_TESTS[@]}"; do
    echo -e "  ${GREEN}✓${NC} ${test}"
  done
  echo ""
fi

if [[ ${#FAILED_TESTS[@]} -gt 0 ]]; then
  echo -e "${RED}Failed tests:${NC}"
  for test in "${FAILED_TESTS[@]}"; do
    echo -e "  ${RED}✗${NC} ${test}"
  done
  echo ""
fi

echo -e "Results saved to: ${GREEN}${RUN_DIR}${NC}"
echo ""

# Create summary report
cat > "${RUN_DIR}/summary.txt" <<EOF
Full Stack Developer Platform - Performance Test Summary
=====================================================

Run Date: $(date)
Profile: ${PROFILE}
Base URL: ${BASE_URL}
CI Mode: ${CI_MODE}

Test Results
------------
Total Tests: ${#TESTS_TO_RUN[@]}
Passed: ${#PASSED_TESTS[@]}
Failed: ${#FAILED_TESTS[@]}

Passed Tests:
$(for test in "${PASSED_TESTS[@]}"; do echo "  ✓ ${test}"; done)

Failed Tests:
$(for test in "${FAILED_TESTS[@]}"; do echo "  ✗ ${test}"; done)

Results Location: ${RUN_DIR}
EOF

# Exit with error if any tests failed
if [[ ${#FAILED_TESTS[@]} -gt 0 ]]; then
  exit 1
fi

echo -e "${GREEN}All tests passed!${NC}"
exit 0
