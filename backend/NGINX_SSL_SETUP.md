# Nginx + SSL Setup for school.dablietech.club

## Prerequisites
- ✅ Domain: `school.dablietech.club`
- ✅ A record pointing to your server IP
- ✅ Backend running on port 8000
- ✅ Server: vmi2494187.contaboserver.net

## Step 1: Install Nginx

SSH into your server and install Nginx:

```bash
ssh dtc@vmi2494187.contaboserver.net

# Update package list
sudo apt update

# Install Nginx
sudo apt install nginx -y

# Enable Nginx to start on boot
sudo systemctl enable nginx

# Start Nginx
sudo systemctl start nginx

# Check status
sudo systemctl status nginx
```

## Step 2: Configure Firewall

Allow HTTP and HTTPS traffic:

```bash
# Allow Nginx Full (HTTP + HTTPS)
sudo ufw allow 'Nginx Full'

# Or allow specific ports
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp

# Check firewall status
sudo ufw status
```

## Step 3: Create Nginx Configuration for Backend

Create a new Nginx configuration file:

```bash
sudo nano /etc/nginx/sites-available/spring-backend
```

Paste the following configuration:

```nginx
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

    # SSL certificates (will be added by Certbot)
    # ssl_certificate /etc/letsencrypt/live/school.dablietech.club/fullchain.pem;
    # ssl_certificate_key /etc/letsencrypt/live/school.dablietech.club/privkey.pem;

    # SSL configuration
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers HIGH:!aNULL:!MD5;
    ssl_prefer_server_ciphers on;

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
```

Save and exit (Ctrl+X, then Y, then Enter).

## Step 4: Enable the Configuration

Create a symbolic link to enable the site:

```bash
# Enable the site
sudo ln -s /etc/nginx/sites-available/spring-backend /etc/nginx/sites-enabled/

# Remove default site if it exists
sudo rm /etc/nginx/sites-enabled/default 2>/dev/null || true

# Test Nginx configuration
sudo nginx -t

# If test is successful, reload Nginx
sudo systemctl reload nginx
```

## Step 5: Install Certbot for SSL

Install Certbot to get free SSL certificates from Let's Encrypt:

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx -y

# Obtain SSL certificate
sudo certbot --nginx -d school.dablietech.club

# Follow the prompts:
# 1. Enter your email address
# 2. Agree to terms of service
# 3. Choose whether to share email with EFF (optional)
# 4. Certbot will automatically configure SSL in Nginx
```

Certbot will:
- Obtain an SSL certificate
- Automatically update your Nginx configuration
- Set up auto-renewal

## Step 6: Verify Auto-Renewal

SSL certificates expire after 90 days. Certbot sets up automatic renewal:

```bash
# Test auto-renewal
sudo certbot renew --dry-run

# Check renewal timer
sudo systemctl status certbot.timer
```

## Step 7: Update Backend CORS Settings

Update your backend `.env` file to allow the new domain:

```bash
cd ~/spring-of-knowledge-backend
nano .env
```

Update the `ALLOWED_ORIGINS`:

```env
ALLOWED_ORIGINS=https://school.dablietech.club,http://localhost:8080,http://127.0.0.1:8080,http://localhost:3000,http://127.0.0.1:3000
```

Restart the backend:

```bash
# If running with uvicorn directly
pkill -f uvicorn
source venv/bin/activate
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000

# Or if running as systemd service
sudo systemctl restart spring-backend
```

**Important:** Change `--host 0.0.0.0` to `--host 127.0.0.1` since Nginx will now handle external connections.

## Step 8: Update Frontend Configuration

Your frontend `.env` is already configured correctly:

```env
VITE_API_BASE_URL=https://school.dablietech.club
```

**Note:** Remove `:8000` from the URL since Nginx listens on port 443 (HTTPS) and proxies to port 8000.

Update your `.env`:

```env
VITE_API_BASE_URL=https://school.dablietech.club
```

## Step 9: Test the Setup

1. **Test backend health:**
   ```bash
   curl https://school.dablietech.club/health
   ```

2. **Test from browser:**
   - Open `http://localhost:8080` (your local frontend)
   - Try to login
   - Check browser console for errors

3. **Check Nginx logs:**
   ```bash
   # Access logs
   sudo tail -f /var/log/nginx/school-backend-access.log

   # Error logs
   sudo tail -f /var/log/nginx/school-backend-error.log
   ```

4. **Check backend logs:**
   ```bash
   # If running with uvicorn
   tail -f ~/spring-of-knowledge-backend/logs/*.log

   # If running as systemd service
   sudo journalctl -u spring-backend -f
   ```

## Troubleshooting

### 502 Bad Gateway

If you get a 502 error, check:

```bash
# Is backend running?
ps aux | grep uvicorn

# Is backend listening on correct port?
sudo netstat -tulpn | grep 8000

# Check Nginx error logs
sudo tail -f /var/log/nginx/school-backend-error.log

# Check backend logs
tail -f ~/spring-of-knowledge-backend/logs/*.log
```

### SSL Certificate Issues

```bash
# Check certificate status
sudo certbot certificates

# Renew certificate manually
sudo certbot renew

# Check Nginx SSL configuration
sudo nginx -t
```

### CORS Errors

If you get CORS errors:

1. Verify `ALLOWED_ORIGINS` in backend `.env`
2. Restart backend after changes
3. Check that Nginx is passing correct headers
4. Check browser console for exact error

### DNS Not Resolving

```bash
# Check DNS from server
nslookup school.dablietech.club

# Check DNS from local machine
nslookup school.dablietech.club

# Ping the domain
ping school.dablietech.club
```

## Useful Commands

```bash
# Restart Nginx
sudo systemctl restart nginx

# Reload Nginx (without dropping connections)
sudo systemctl reload nginx

# Check Nginx status
sudo systemctl status nginx

# Test Nginx configuration
sudo nginx -t

# View Nginx access logs
sudo tail -f /var/log/nginx/school-backend-access.log

# View Nginx error logs
sudo tail -f /var/log/nginx/school-backend-error.log

# Check SSL certificate
sudo certbot certificates

# Renew SSL certificate
sudo certbot renew
```

## Security Recommendations

1. **Keep software updated:**
   ```bash
   sudo apt update && sudo apt upgrade -y
   ```

2. **Enable firewall:**
   ```bash
   sudo ufw enable
   sudo ufw status
   ```

3. **Set up fail2ban (optional but recommended):**
   ```bash
   sudo apt install fail2ban -y
   sudo systemctl enable fail2ban
   sudo systemctl start fail2ban
   ```

4. **Regular backups:**
   - Your automatic backup system is already configured
   - Backup Nginx configuration: `/etc/nginx/sites-available/`
   - Backup SSL certificates: `/etc/letsencrypt/`

## Performance Optimization

Add to your Nginx configuration for better performance:

```nginx
# Add to http block in /etc/nginx/nginx.conf
http {
    # Gzip compression
    gzip on;
    gzip_vary on;
    gzip_min_length 1000;
    gzip_types text/plain text/css application/json application/javascript text/xml application/xml application/xml+rss text/javascript;

    # Connection timeout
    keepalive_timeout 65;

    # Buffer sizes
    client_body_buffer_size 10K;
    client_header_buffer_size 1k;
    large_client_header_buffers 2 1k;
}
```

Then reload Nginx:
```bash
sudo systemctl reload nginx
```

## Complete Setup Checklist

- [ ] Install Nginx
- [ ] Configure firewall (ports 80, 443)
- [ ] Create Nginx configuration file
- [ ] Enable Nginx site
- [ ] Install Certbot
- [ ] Obtain SSL certificate
- [ ] Update backend CORS settings
- [ ] Change backend to listen on 127.0.0.1:8000
- [ ] Update frontend .env (remove :8000)
- [ ] Test HTTPS connection
- [ ] Verify auto-renewal works
- [ ] Monitor logs for errors

---

**Last Updated:** 2025-10-07
