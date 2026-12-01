#!/usr/bin/env bash
# UI-1 regression verification (no test framework required).
# Run from frontend/: ./verify-ui1.sh
set -u
fail=0

# 1. Tailwind must be processed: no raw directives in built CSS.
if grep -rq '@tailwind' build/app/immutable/assets/*.css 2>/dev/null; then
  echo "FAIL: unprocessed @tailwind directives found"; fail=1
else
  echo "PASS: no unprocessed @tailwind directives"
fi
if grep -rq '@apply' build/app/immutable/assets/*.css 2>/dev/null; then
  echo "FAIL: unprocessed @apply directives found"; fail=1
else
  echo "PASS: no unprocessed @apply directives"
fi
# Processed utilities must be present.
grep -rq 'display:flex' build/app/immutable/assets/*.css 2>/dev/null \
  && echo "PASS: processed utility (display:flex) present" \
  || { echo "FAIL: display:flex missing"; fail=1; }

# 2. Version must match package.json.
PKG_VER=$(node -e "console.log(require('./package.json').version)")
if grep -rq "$PKG_VER" build/app/immutable/nodes/*.js 2>/dev/null; then
  echo "PASS: version $PKG_VER present in build"
else
  echo "FAIL: version $PKG_VER not found in build"; fail=1
fi

# 3. Provider/model filtering must be keyed by provider.
if grep -q 'models\[\$provider\]\|\$allModelData.models\[\$provider\]' src/lib/stores/prompt.ts 2>/dev/null; then
  echo "PASS: availableModels derived from provider"
else
  echo "FAIL: provider-keyed model filtering not found"; fail=1
fi

[ "$fail" -eq 0 ] && echo "UI-1 verification: ALL PASS" || echo "UI-1 verification: FAILURES"
exit "$fail"
