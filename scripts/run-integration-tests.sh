#!/bin/bash
# Run integration tests for the full-stack developer platform
#
# Usage:
#   ./scripts/run-integration-tests.sh [options]
#
# Options:
#   --api-only       Run only API tests
#   --worker-only    Run only worker tests
#   --auth           Run only authentication tests
#   --messaging      Run only messaging tests
#   --email          Run only email tests
#   --verbose        Enable verbose output
#   --coverage       Generate coverage report
#   --failfast       Stop on first failure

set -e

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Default values
RUN_API=true
RUN_WORKER=true
MARKER=""
VERBOSE=""
COVERAGE=""
FAILFAST=""

# Parse arguments
while [[ $# -gt 0 ]]; do
  case $1 in
    --api-only)
      RUN_WORKER=false
      shift
      ;;
    --worker-only)
      RUN_API=false
      shift
      ;;
    --auth)
      MARKER="-m auth"
      shift
      ;;
    --messaging)
      MARKER="-m messaging"
      shift
      ;;
    --email)
      MARKER="-m email"
      shift
      ;;
    --verbose)
      VERBOSE="-vv"
      shift
      ;;
    --coverage)
      COVERAGE="--cov --cov-report=html --cov-report=term"
      shift
      ;;
    --failfast)
      FAILFAST="-x"
      shift
      ;;
    *)
      echo "Unknown option: $1"
      exit 1
      ;;
  esac
done

echo -e "${BLUE}================================${NC}"
echo -e "${BLUE}Integration Test Runner${NC}"
echo -e "${BLUE}================================${NC}"
echo ""

# Ensure test DB exists on local Docker (skipped in CI via script)
bash scripts/ensure-integration-test-database.sh

# Align with infra/compose credentials unless TEST_DATABASE_URL is set (CI uses postgres:postgres)
if [ -z "$TEST_DATABASE_URL" ]; then
  export TEST_DATABASE_URL
  TEST_DATABASE_URL="$(uv run python -c "from shared.integration_test_env import resolve_test_database_url; print(resolve_test_database_url())")"
  echo -e "${YELLOW}TEST_DATABASE_URL not set; using:${NC} $TEST_DATABASE_URL"
fi

# Check for test Redis
if [ -z "$TEST_REDIS_URL" ]; then
  echo -e "${YELLOW}Warning: TEST_REDIS_URL not set${NC}"
  echo "Using default: redis://localhost:6379/15"
  export TEST_REDIS_URL="redis://localhost:6379/15"
fi

echo ""

# Function to run tests for a service
run_tests() {
  local service=$1
  local test_path=$2
  
  echo -e "${BLUE}Running $service integration tests...${NC}"
  echo ""
  
  cd "$test_path"
  
  if uv run --extra dev pytest $MARKER $VERBOSE $COVERAGE $FAILFAST -m "integration"; then
    echo ""
    echo -e "${GREEN}✓ $service tests passed${NC}"
    return 0
  else
    echo ""
    echo -e "${RED}✗ $service tests failed${NC}"
    return 1
  fi
}

# Track results
api_result=0
worker_result=0

# Run API tests
if [ "$RUN_API" = true ]; then
  if ! run_tests "api" "apps/api"; then
    api_result=1
  fi
  echo ""
fi

# Run worker tests
if [ "$RUN_WORKER" = true ]; then
  if ! run_tests "worker" "apps/worker"; then
    worker_result=1
  fi
  echo ""
fi

# Summary
echo -e "${BLUE}================================${NC}"
echo -e "${BLUE}Test Summary${NC}"
echo -e "${BLUE}================================${NC}"

if [ "$RUN_API" = true ]; then
  if [ $api_result -eq 0 ]; then
    echo -e "${GREEN}✓ api: PASSED${NC}"
  else
    echo -e "${RED}✗ api: FAILED${NC}"
  fi
fi

if [ "$RUN_WORKER" = true ]; then
  if [ $worker_result -eq 0 ]; then
    echo -e "${GREEN}✓ worker: PASSED${NC}"
  else
    echo -e "${RED}✗ worker: FAILED${NC}"
  fi
fi

echo ""

# Exit with failure if any tests failed
if [ $api_result -ne 0 ] || [ $worker_result -ne 0 ]; then
  echo -e "${RED}Some tests failed${NC}"
  exit 1
else
  echo -e "${GREEN}All tests passed!${NC}"
  exit 0
fi
