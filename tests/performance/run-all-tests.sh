#!/usr/bin/env bash
#
# Run all performance tests (k6 + Python load tests)
#
# Usage:
#   ./run-all-tests.sh [options]
#
# Options:
#   --skip-k6        Skip k6 tests
#   --skip-python    Skip Python load tests
#   --ci             Run in CI mode
#   --help           Show this help message

set -euo pipefail

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/../.." && pwd)"
SKIP_K6=false
SKIP_PYTHON=false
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
    --skip-k6)
      SKIP_K6=true
      shift
      ;;
    --skip-python)
      SKIP_PYTHON=true
      shift
      ;;
    --ci)
      CI_MODE=true
      shift
      ;;
    --help)
      echo "Usage: $0 [options]"
      echo ""
      echo "Options:"
      echo "  --skip-k6        Skip k6 tests"
      echo "  --skip-python    Skip Python load tests"
      echo "  --ci             Run in CI mode"
      echo "  --help           Show this help message"
      exit 0
      ;;
    *)
      echo -e "${RED}Unknown option: $1${NC}"
      exit 1
      ;;
  esac
done

echo -e "${BLUE}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  Full Stack Developer Platform - Performance Suite    ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════════╝${NC}"
echo ""

TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
RESULTS_DIR="${SCRIPT_DIR}/results/${TIMESTAMP}"
mkdir -p "${RESULTS_DIR}"

echo -e "${BLUE}Configuration:${NC}"
echo -e "  CI Mode:       ${GREEN}${CI_MODE}${NC}"
echo -e "  Skip k6:       ${GREEN}${SKIP_K6}${NC}"
echo -e "  Skip Python:   ${GREEN}${SKIP_PYTHON}${NC}"
echo -e "  Results Dir:   ${GREEN}${RESULTS_DIR}${NC}"
echo ""

# Track results
TOTAL_SUITES=0
PASSED_SUITES=0
FAILED_SUITES=0

# Run k6 tests
if [[ "${SKIP_K6}" == "false" ]]; then
  echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
  echo -e "${BLUE}  Running k6 Performance Tests${NC}"
  echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
  echo ""
  
  TOTAL_SUITES=$((TOTAL_SUITES + 1))
  
  K6_OPTIONS=()
  if [[ "${CI_MODE}" == "true" ]]; then
    K6_OPTIONS+=("--ci")
  fi
  
  if "${SCRIPT_DIR}/run-k6-tests.sh" "${K6_OPTIONS[@]}" --output "${RESULTS_DIR}/k6"; then
    echo -e "${GREEN}✓ k6 tests passed${NC}"
    PASSED_SUITES=$((PASSED_SUITES + 1))
  else
    echo -e "${RED}✗ k6 tests failed${NC}"
    FAILED_SUITES=$((FAILED_SUITES + 1))
  fi
  echo ""
else
  echo -e "${YELLOW}Skipping k6 tests${NC}"
  echo ""
fi

# Run Python load tests
if [[ "${SKIP_PYTHON}" == "false" ]]; then
  echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
  echo -e "${BLUE}  Running Python Load Tests${NC}"
  echo -e "${BLUE}═══════════════════════════════════════════════════════════${NC}"
  echo ""
  
  TOTAL_SUITES=$((TOTAL_SUITES + 1))
  
  # Change to project root for Python tests
  cd "${PROJECT_ROOT}"
  
  # Set test environment
  export TEST_DATABASE_URL="${TEST_DATABASE_URL:-postgresql+asyncpg://fsdp_user:fsdp_password@localhost:5432/fsdp_platform_test}"
  export TEST_REDIS_URL="${TEST_REDIS_URL:-redis://localhost:6379/15}"
  
  PYTEST_OPTIONS=(
    "tests/load/"
    "-v"
    "--tb=short"
    "--log-cli-level=INFO"
  )
  
  if [[ "${CI_MODE}" == "true" ]]; then
    PYTEST_OPTIONS+=("-m" "not slow")
  fi
  
  # Run pytest
  if pytest "${PYTEST_OPTIONS[@]}" | tee "${RESULTS_DIR}/python-load-tests.log"; then
    echo -e "${GREEN}✓ Python load tests passed${NC}"
    PASSED_SUITES=$((PASSED_SUITES + 1))
  else
    echo -e "${RED}✗ Python load tests failed${NC}"
    FAILED_SUITES=$((FAILED_SUITES + 1))
  fi
  echo ""
else
  echo -e "${YELLOW}Skipping Python load tests${NC}"
  echo ""
fi

# Generate overall summary
echo -e "${BLUE}╔══════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║  Overall Test Summary                                        ║${NC}"
echo -e "${BLUE}╚══════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "Total Suites:  ${TOTAL_SUITES}"
echo -e "${GREEN}Passed:        ${PASSED_SUITES}${NC}"
echo -e "${RED}Failed:        ${FAILED_SUITES}${NC}"
echo ""
echo -e "Results saved to: ${GREEN}${RESULTS_DIR}${NC}"
echo ""

# Create summary report
cat > "${RESULTS_DIR}/overall-summary.txt" <<EOF
Full Stack Developer Platform - Overall Performance Test Summary
==============================================================

Run Date: $(date)
CI Mode: ${CI_MODE}

Test Suite Results
------------------
Total Suites: ${TOTAL_SUITES}
Passed: ${PASSED_SUITES}
Failed: ${FAILED_SUITES}

k6 Tests: $(if [[ "${SKIP_K6}" == "false" ]]; then echo "Run"; else echo "Skipped"; fi)
Python Load Tests: $(if [[ "${SKIP_PYTHON}" == "false" ]]; then echo "Run"; else echo "Skipped"; fi)

Results Location: ${RESULTS_DIR}
EOF

# Exit with error if any suites failed
if [[ ${FAILED_SUITES} -gt 0 ]]; then
  echo -e "${RED}Some test suites failed. See logs for details.${NC}"
  exit 1
fi

echo -e "${GREEN}All test suites passed!${NC}"
exit 0
