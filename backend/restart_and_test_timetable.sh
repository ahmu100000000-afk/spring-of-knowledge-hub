#!/bin/bash

echo "🔄 Restarting Spring Backend Service..."
sudo systemctl restart spring-backend.service

echo "⏳ Waiting for service to start..."
sleep 5

echo "📊 Checking service status..."
sudo systemctl status spring-backend.service --no-pager | head -20

echo ""
echo "🧪 Testing timetable endpoints..."
echo ""

# Test time-slots endpoint
echo "1️⃣ Testing GET /api/timetable/time-slots"
curl -s -o /dev/null -w "Status: %{http_code}\n" https://school.dablietech.club/api/timetable/time-slots

# Test entries endpoint
echo "2️⃣ Testing GET /api/timetable/entries"
curl -s -o /dev/null -w "Status: %{http_code}\n" https://school.dablietech.club/api/timetable/entries

# Test rooms endpoint
echo "3️⃣ Testing GET /api/timetable/rooms"
curl -s -o /dev/null -w "Status: %{http_code}\n" https://school.dablietech.club/api/timetable/rooms

# Test conflicts endpoint
echo "4️⃣ Testing GET /api/timetable/conflicts"
curl -s -o /dev/null -w "Status: %{http_code}\n" https://school.dablietech.club/api/timetable/conflicts

# Test stats endpoint
echo "5️⃣ Testing GET /api/timetable/stats"
curl -s -o /dev/null -w "Status: %{http_code}\n" https://school.dablietech.club/api/timetable/stats

echo ""
echo "✅ All endpoints should return 401 (Unauthorized) instead of 404 (Not Found)"
echo "   This confirms the routes are registered correctly."
echo ""
echo "📝 Note: 401 means authentication is required, which is expected."
echo "   404 means the route doesn't exist, which was the problem."
