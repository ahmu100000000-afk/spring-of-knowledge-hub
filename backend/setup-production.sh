#!/bin/bash
#
# Production Setup Script for Spring of Knowledge Backend
# This script sets up Nginx, SSL, and systemd service
#
# Usage: sudo bash setup-production.sh
#

set -e  # Exit on error

echo "========================================================================"
echo "   Spring of Knowledge Backend - Production Setup"
echo "========================================================================"
echo ""

# Check if running as root
if [ "$EUID" -ne 0 ]; then
    echo "❌ Please run as root (use sudo)"
    exit 1
fi

echo "📋 Step 1: Installing Nginx..."
apt update
apt install nginx -y
systemctl enable nginx
systemctl start nginx
echo "✅ Nginx installed"
echo ""

echo "📋 Step 2: Configuring Firewall..."
ufw allow 'Nginx Full'
ufw allow 22/tcp  # SSH
echo "✅ Firewall configured"
echo ""

echo "📋 Step 3: Setting up Nginx configuration..."
# Copy nginx config
cp /home/dtc/spring-of-knowledge-backend/nginx-spring-backend.conf /etc/nginx/sites-available/spring-backend

# Enable site
ln -sf /etc/nginx/sites-available/spring-backend /etc/nginx/sites-enabled/

# Remove default site
rm -f /etc/nginx/sites-enabled/default

# Test configuration
nginx -t

# Reload nginx
systemctl reload nginx
echo "✅ Nginx configured"
echo ""

echo "📋 Step 4: Installing Certbot for SSL..."
apt install certbot python3-certbot-nginx -y
echo "✅ Certbot installed"
echo ""

echo "📋 Step 5: Obtaining SSL certificate..."
echo "⚠️  You will be prompted for:"
echo "   1. Email address"
echo "   2. Terms of service agreement"
echo "   3. Email sharing preference"
echo ""
certbot --nginx -d school.dablietech.club
echo "✅ SSL certificate obtained"
echo ""

echo "📋 Step 6: Setting up systemd service..."
# Copy service file
cp /home/dtc/spring-of-knowledge-backend/spring-backend.service /etc/systemd/system/

# Reload systemd
systemctl daemon-reload

# Stop any running uvicorn processes
pkill -f uvicorn || true

# Enable and start service
systemctl enable spring-backend
systemctl start spring-backend

# Wait a moment for service to start
sleep 2

# Check status
systemctl status spring-backend --no-pager
echo "✅ Systemd service configured"
echo ""

echo "📋 Step 7: Verifying setup..."
echo ""
echo "Checking backend health..."
sleep 2
if curl -f http://127.0.0.1:8000/health > /dev/null 2>&1; then
    echo "✅ Backend is responding on port 8000"
else
    echo "⚠️  Backend may not be responding yet - check logs"
fi
echo ""

echo "Checking HTTPS..."
if curl -f https://school.dablietech.club/health > /dev/null 2>&1; then
    echo "✅ HTTPS is working!"
else
    echo "⚠️  HTTPS not responding yet - may need DNS propagation"
fi
echo ""

echo "========================================================================"
echo "   ✅ Production Setup Complete!"
echo "========================================================================"
echo ""
echo "📊 Service Status:"
systemctl status spring-backend --no-pager | grep Active
echo ""
echo "🔗 Your API is now available at:"
echo "   https://school.dablietech.club"
echo ""
echo "📝 Useful Commands:"
echo "   sudo systemctl status spring-backend    # Check service status"
echo "   sudo systemctl restart spring-backend   # Restart service"
echo "   sudo systemctl stop spring-backend      # Stop service"
echo "   sudo systemctl start spring-backend     # Start service"
echo "   sudo journalctl -u spring-backend -f    # View logs"
echo "   sudo nginx -t                           # Test nginx config"
echo "   sudo systemctl reload nginx             # Reload nginx"
echo ""
echo "🔐 SSL Certificate:"
echo "   Auto-renewal is configured"
echo "   Test renewal: sudo certbot renew --dry-run"
echo ""
echo "⚠️  Next Steps:"
echo "   1. Update backend .env with CORS settings:"
echo "      ALLOWED_ORIGINS=https://school.dablietech.club,http://localhost:8080"
echo "   2. Restart backend: sudo systemctl restart spring-backend"
echo "   3. Test from your frontend at http://localhost:8080"
echo ""
echo "========================================================================"
