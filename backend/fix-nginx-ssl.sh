#!/bin/bash
#
# Fix Nginx SSL Configuration
# This script properly configures Nginx with the existing SSL certificate
#

set -e

echo "========================================================================"
echo "   Fixing Nginx SSL Configuration"
echo "========================================================================"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root (use sudo)"
    exit 1
fi

echo "📋 Step 1: Removing conflicting configurations..."
# Remove any conflicting configs
rm -f /etc/nginx/sites-enabled/default
rm -f /etc/nginx/sites-available/default
echo "✅ Conflicting configs removed"
echo ""

echo "📋 Step 2: Creating proper Nginx configuration with SSL..."
cat > /etc/nginx/sites-available/spring-backend << 'EOF'
# HTTP server - redirects to HTTPS
server {
    listen 80;
    listen [::]:80;
    server_name school.dablietech.club;

    # Redirect all HTTP requests to HTTPS
    return 301 https://$server_name$request_uri;
}

# HTTPS server
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name school.dablietech.club;

    # SSL certificates
    ssl_certificate /etc/letsencrypt/live/school.dablietech.club/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/school.dablietech.club/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    # Security headers
    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Maximum upload size
    client_max_body_size 10M;

    # Logging
    access_log /var/log/nginx/school-backend-access.log;
    error_log /var/log/nginx/school-backend-error.log;

    # Proxy to FastAPI backend
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Host $server_name;

        # WebSocket support
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";

        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # WebSocket endpoint
    location /ws {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # WebSocket timeouts
        proxy_connect_timeout 7d;
        proxy_send_timeout 7d;
        proxy_read_timeout 7d;
    }

    # Health check endpoint
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        access_log off;
    }
}
EOF

echo "✅ Nginx configuration created"
echo ""

echo "📋 Step 3: Enabling site..."
ln -sf /etc/nginx/sites-available/spring-backend /etc/nginx/sites-enabled/
echo "✅ Site enabled"
echo ""

echo "📋 Step 4: Testing Nginx configuration..."
nginx -t
echo "✅ Nginx configuration valid"
echo ""

echo "📋 Step 5: Reloading Nginx..."
systemctl reload nginx
echo "✅ Nginx reloaded"
echo ""

echo "📋 Step 6: Setting up systemd service..."
# Stop any running uvicorn
pkill -f uvicorn || true

# Copy service file if it exists
if [ -f /home/dtc/spring-of-knowledge-backend/spring-backend.service ]; then
    cp /home/dtc/spring-of-knowledge-backend/spring-backend.service /etc/systemd/system/

    # Reload systemd
    systemctl daemon-reload

    # Enable and start service
    systemctl enable spring-backend
    systemctl start spring-backend

    echo "✅ Systemd service configured"
else
    echo "⚠️  Service file not found, skipping systemd setup"
    echo "   Starting backend manually..."
    cd /home/dtc/spring-of-knowledge-backend
    source venv/bin/activate
    nohup uvicorn app.main:app --host 127.0.0.1 --port 8000 > backend.log 2>&1 &
    echo "✅ Backend started manually"
fi
echo ""

echo "📋 Step 7: Verifying setup..."
echo ""
sleep 3

echo "Checking backend health..."
if curl -f http://127.0.0.1:8000/health > /dev/null 2>&1; then
    echo "✅ Backend is responding on port 8000"
else
    echo "⚠️  Backend may not be responding yet"
fi
echo ""

echo "Checking HTTPS..."
if curl -f https://school.dablietech.club/health > /dev/null 2>&1; then
    echo "✅ HTTPS is working!"
else
    echo "⚠️  HTTPS not responding yet - checking logs..."
    tail -n 5 /var/log/nginx/school-backend-error.log
fi
echo ""

echo "========================================================================"
echo "   ✅ Setup Complete!"
echo "========================================================================"
echo ""
echo "🔗 Your API is available at:"
echo "   https://school.dablietech.club"
echo ""
echo "📝 Useful Commands:"
echo "   sudo systemctl status spring-backend    # Check service"
echo "   sudo journalctl -u spring-backend -f    # View logs"
echo "   sudo systemctl reload nginx             # Reload nginx"
echo "   curl https://school.dablietech.club/health  # Test API"
echo ""
echo "⚠️  Don't forget to update backend .env CORS:"
echo "   ALLOWED_ORIGINS=https://school.dablietech.club,http://localhost:8080"
echo "   Then: sudo systemctl restart spring-backend"
echo ""
echo "========================================================================"
