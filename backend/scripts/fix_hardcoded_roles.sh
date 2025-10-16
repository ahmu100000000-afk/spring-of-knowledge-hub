#!/bin/bash

# Script to help identify files that need RBAC fixes
# Usage: ./scripts/fix_hardcoded_roles.sh

echo "=== RBAC Hardcoded Role Check Finder ==="
echo ""
echo "Searching for hardcoded role checks in router files..."
echo ""

cd "$(dirname "$0")/.." || exit

# Find all files with hardcoded role checks
echo "Files with hardcoded role checks (excluding auth.py and rbac.py):"
echo ""

grep -rn "if.*current_user.*get.*role.*admin\|if.*current_user.*get.*role.*super\|if.*current_user.*get.*role.*teacher" \
    app/routers/*.py \
    | grep -v "auth.py" \
    | grep -v "rbac.py" \
    | grep -v "# Regular users\|# Branch filtering\|# Data isolation\|# Teachers can only" \
    | cut -d: -f1 \
    | sort -u \
    | while read -r file; do
        count=$(grep -c "if.*current_user.*get.*role.*admin\|if.*current_user.*get.*role.*super" "$file" 2>/dev/null || echo "0")
        echo "  - $file ($count occurrences)"
    done

echo ""
echo "=== Detailed Occurrences ==="
echo ""

# Show detailed occurrences
grep -rn "if.*current_user.*get.*role.*admin\|if.*current_user.*get.*role.*super\|if.*current_user.*get.*role.*teacher" \
    app/routers/*.py \
    | grep -v "auth.py" \
    | grep -v "rbac.py" \
    | head -20

echo ""
echo "=== Recommendations ==="
echo ""
echo "Priority files to fix based on endpoint count:"
echo ""

# Count POST, PUT, PATCH, DELETE endpoints per file
for file in app/routers/*.py; do
    if [[ "$file" == *"auth.py"* ]] || [[ "$file" == *"rbac.py"* ]]; then
        continue
    fi

    role_checks=$(grep -c "if.*current_user.*get.*role" "$file" 2>/dev/null || echo "0")

    if [ "$role_checks" -gt 0 ]; then
        endpoints=$(grep -c "@router\.\(post\|put\|patch\|delete\)" "$file" 2>/dev/null || echo "0")
        echo "  $file: $role_checks role checks, $endpoints mutation endpoints"
    fi
done | sort -t: -k2 -rn | head -10

echo ""
echo "=== Next Steps ==="
echo ""
echo "1. Review RBAC_HARDCODED_ROLE_FIX_SUMMARY.md for the full strategy"
echo "2. Fix one file at a time, starting with high-priority files"
echo "3. Test each fixed endpoint"
echo "4. Update permission assignments in the database"
echo ""
