#!/bin/bash
#
# Restart the Spring Backend Service to Load Updated Code
#
# This script must be run with sudo privileges or by a user with
# systemctl permissions for the spring-backend service.
#

echo "=================================="
echo "Restarting Spring Backend Service"
echo "=================================="
echo ""

# Check if we have sudo
if ! sudo -n true 2>/dev/null; then
    echo "⚠️  This script requires sudo privileges"
    echo ""
    echo "Please run:"
    echo "  sudo systemctl restart spring-backend.service"
    echo ""
    exit 1
fi

echo "🔄 Restarting spring-backend service..."
sudo systemctl restart spring-backend.service

# Wait for service to start
sleep 3

echo ""
echo "📊 Service Status:"
sudo systemctl status spring-backend.service --no-pager -l | head -20

echo ""
echo "✅ Service restarted!"
echo ""
echo "To verify the fix is working:"
echo "1. Test /auth/me endpoint"
echo "2. Check that permissions array is populated"
echo ""
