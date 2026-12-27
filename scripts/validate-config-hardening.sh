#!/bin/bash

# Configuration Hardening Validation Script
# Validates that security hardening requirements are met

set -e

echo "=================================================="
echo "Configuration Hardening Validation"
echo "=================================================="
echo ""

# Colors
GREEN='\033[0;32m'
RED='\033[0;31m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

PASS=0
FAIL=0

check() {
    if [ $1 -eq 0 ]; then
        echo -e "${GREEN}✅ PASS${NC}: $2"
        PASS=$((PASS + 1))
    else
        echo -e "${RED}❌ FAIL${NC}: $2"
        FAIL=$((FAIL + 1))
    fi
}

echo "1. Checking secrets management module..."
if [ -f "packages/config/src/py_config/secrets.py" ]; then
    check 0 "Secrets management module exists"
    
    # Check for key classes
    if grep -q "class SecretsManager" packages/config/src/py_config/secrets.py; then
        check 0 "SecretsManager class defined"
    else
        check 1 "SecretsManager class missing"
    fi
    
    if grep -q "SecretBackend" packages/config/src/py_config/secrets.py; then
        check 0 "SecretBackend enum defined"
    else
        check 1 "SecretBackend enum missing"
    fi
else
    check 1 "Secrets management module not found"
fi

echo ""
echo "2. Checking redaction utilities..."
if [ -f "packages/config/src/py_config/redaction.py" ]; then
    check 0 "Redaction module exists"
    
    if grep -q "def redact_dict" packages/config/src/py_config/redaction.py; then
        check 0 "redact_dict function defined"
    else
        check 1 "redact_dict function missing"
    fi
    
    if grep -q "def redact_url" packages/config/src/py_config/redaction.py; then
        check 0 "redact_url function defined"
    else
        check 1 "redact_url function missing"
    fi
else
    check 1 "Redaction module not found"
fi

echo ""
echo "3. Checking validation utilities..."
if [ -f "packages/config/src/py_config/validation.py" ]; then
    check 0 "Validation module exists"
    
    if grep -q "fail_fast_on_invalid_config" packages/config/src/py_config/validation.py; then
        check 0 "fail_fast_on_invalid_config function defined"
    else
        check 1 "fail_fast_on_invalid_config function missing"
    fi
    
    if grep -q "validate_production_config" packages/config/src/py_config/validation.py; then
        check 0 "validate_production_config function defined"
    else
        check 1 "validate_production_config function missing"
    fi
else
    check 1 "Validation module not found"
fi

echo ""
echo "4. Checking service integration..."
if grep -q "fail_fast_on_invalid_config" apps/api/src/api/main.py; then
    check 0 "API service has fail-fast validation"
else
    check 1 "API service missing fail-fast validation"
fi

if grep -q "fail_fast_on_invalid_config" apps/worker/src/worker/main.py; then
    check 0 "Worker service has fail-fast validation"
else
    check 1 "Worker service missing fail-fast validation"
fi

echo ""
echo "5. Checking infrastructure config updates..."
if grep -q "validate_api_keys" packages/infrastructure/src/infrastructure/config/settings.py; then
    check 0 "Infrastructure config has validation methods"
else
    check 1 "Infrastructure config missing validation methods"
fi

echo ""
echo "6. Checking documentation..."
if [ -f "docs/architecture/secrets-management.md" ]; then
    check 0 "Secrets management documentation exists"
else
    check 1 "Secrets management documentation missing"
fi

if [ -f "docs/security/configuration-security-guidelines.md" ]; then
    check 0 "Security guidelines documentation exists"
else
    check 1 "Security guidelines documentation missing"
fi

echo ""
echo "7. Checking test coverage..."
if [ -f "packages/config/tests/test_secrets.py" ]; then
    check 0 "Secrets tests exist"
else
    check 1 "Secrets tests missing"
fi

if [ -f "packages/config/tests/test_redaction.py" ]; then
    check 0 "Redaction tests exist"
else
    check 1 "Redaction tests missing"
fi

if [ -f "packages/config/tests/test_validation.py" ]; then
    check 0 "Validation tests exist"
else
    check 1 "Validation tests missing"
fi

echo ""
echo "8. Checking for hardcoded secrets..."
HARDCODED_SECRETS=$(grep -r -E "(password|secret|key|token)\s*=\s*['\"][a-zA-Z0-9]{8,}['\"]" apps/ packages/ --include="*.py" | grep -v "test" | grep -v "example" | grep -v "#" || true)

if [ -z "$HARDCODED_SECRETS" ]; then
    check 0 "No hardcoded secrets found in source code"
else
    check 1 "Potential hardcoded secrets found"
    echo -e "${YELLOW}Warning: Review these matches:${NC}"
    echo "$HARDCODED_SECRETS" | head -5
fi

echo ""
echo "9. Checking .gitignore for secrets..."
if grep -q "\.env" .gitignore; then
    check 0 ".env files ignored"
else
    check 1 ".env files not ignored"
fi

if grep -q "secrets/" .gitignore || grep -q "\*.key" .gitignore; then
    check 0 "Secret files/directories ignored"
else
    check 1 "Secret files/directories should be added to .gitignore"
fi

echo ""
echo "10. Checking configuration validation in pyproject.toml..."
if grep -q "py-config" packages/config/pyproject.toml; then
    check 0 "py-config package properly configured"
else
    check 1 "py-config package configuration missing"
fi

echo ""
echo "=================================================="
echo "SUMMARY"
echo "=================================================="
echo -e "${GREEN}Passed: $PASS${NC}"
echo -e "${RED}Failed: $FAIL${NC}"
echo ""

if [ $FAIL -eq 0 ]; then
    echo -e "${GREEN}✅ All validation checks passed!${NC}"
    echo "Configuration hardening is complete."
    exit 0
else
    echo -e "${RED}❌ Some validation checks failed.${NC}"
    echo "Please address the failed checks above."
    exit 1
fi
