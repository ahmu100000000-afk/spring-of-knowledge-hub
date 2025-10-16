# Quick Start Guide - Spring of Knowledge Backend Deployment

## For Your Server Deployment

### Method 1: One-Command Deployment (Easiest)

SSH into your server and run:

```bash
# Clone the repository
git clone https://github.com/yourusername/spring-of-knowledge-hub.git
cd spring-of-knowledge-hub/backend

# Run automated deployment
python3 deploy.py --admin-email admin@yourschool.com --admin-password YourSecurePassword123
```

That's it! The script will:
- ✅ Check if Python 3.8+ is installed
- ✅ Check if MongoDB is running
- ✅ Create `.env` configuration file
- ✅ Set up Python virtual environment
- ✅ Install all dependencies
- ✅ Populate 200+ permissions
- ✅ Create all roles (superadmin, admin, teacher, student, parent)
- ✅ Create your superadmin account
- ✅ Verify everything works

### Method 2: Step-by-Step (If automated fails)

```bash
# 1. Install prerequisites
sudo apt update
sudo apt install python3 python3-pip python3-venv mongodb

# 2. Start MongoDB
sudo systemctl start mongod
sudo systemctl enable mongod

# 3. Clone and navigate
git clone https://github.com/yourusername/spring-of-knowledge-hub.git
cd spring-of-knowledge-hub/backend

# 4. Create virtual environment
python3 -m venv venv
source venv/bin/activate

# 5. Install dependencies
pip install -r requirements.txt

# 6. Create .env file
cp .env.example .env
# Edit .env with your settings
nano .env

# 7. Populate RBAC system
python3 populate_complete_rbac.py

# 8. Create superadmin
python3 create_supersuperadmin_rbac.py --email admin@yourschool.com --password SecurePass123

# 9. Start server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

## Running as a Service (Production)

### Create systemd service:

```bash
# 1. Move application to production directory
sudo mkdir -p /var/www/spring-backend
sudo cp -r /path/to/backend/* /var/www/spring-backend/
sudo chown -R www-data:www-data /var/www/spring-backend

# 2. Set up as www-data user
cd /var/www/spring-backend
sudo -u www-data python3 -m venv venv
sudo -u www-data venv/bin/pip install -r requirements.txt
sudo -u www-data venv/bin/python3 deploy.py --admin-email admin@yourschool.com --admin-password SecurePass123

# 3. Create service file
sudo nano /etc/systemd/system/spring-backend.service
```

**Paste this into the service file:**
```ini
[Unit]
Description=Spring of Knowledge Backend API
After=network.target mongodb.service
Wants=mongodb.service

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=/var/www/spring-backend
Environment="PATH=/var/www/spring-backend/venv/bin"
ExecStart=/var/www/spring-backend/venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Enable and start the service:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable spring-backend
sudo systemctl start spring-backend
sudo systemctl status spring-backend
```

## Setting up Nginx (Recommended)

```bash
# Install Nginx
sudo apt install nginx

# Create Nginx configuration
sudo nano /etc/nginx/sites-available/spring-backend
```

**Paste this configuration:**
```nginx
server {
    listen 80;
    server_name api.yourschool.com;  # Change this to your domain

    client_max_body_size 10M;

    location / {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location /ws {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

**Enable the configuration:**
```bash
sudo ln -s /etc/nginx/sites-available/spring-backend /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

## Adding SSL (HTTPS)

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx

# Get SSL certificate
sudo certbot --nginx -d api.yourschool.com

# Test auto-renewal
sudo certbot renew --dry-run
```

## Verify Deployment

```bash
# Test health endpoint
curl http://localhost:8000/health

# Test authentication
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@yourschool.com","password":"YourSecurePassword123"}'
```

## Useful Commands

```bash
# View logs
sudo journalctl -u spring-backend -f

# Restart service
sudo systemctl restart spring-backend

# Stop service
sudo systemctl stop spring-backend

# Check status
sudo systemctl status spring-backend

# Check MongoDB status
sudo systemctl status mongod

# Backup database
mongodump --db spring_of_knowledge --out /backups/$(date +%Y%m%d)

# Restore database
mongorestore --db spring_of_knowledge /backups/20240101/spring_of_knowledge
```

## Default Credentials

After deployment, you can login with:
- **Email:** `admin@yourschool.com` (or whatever you specified)
- **Password:** `YourSecurePassword123` (or whatever you specified)

**⚠️ IMPORTANT: Change the password immediately after first login!**

## Troubleshooting

### MongoDB not running
```bash
sudo systemctl start mongod
sudo systemctl enable mongod
```

### Port 8000 already in use
```bash
sudo lsof -i :8000
sudo kill -9 <PID>
```

### Permission denied errors
```bash
sudo chown -R www-data:www-data /var/www/spring-backend
sudo chmod -R 755 /var/www/spring-backend
```

### Cannot connect to MongoDB
Check MongoDB configuration:
```bash
sudo nano /etc/mongod.conf
# Ensure: bindIp: 127.0.0.1
sudo systemctl restart mongod
```

## Next Steps

1. **Update .env** with production values
2. **Change admin password** after first login
3. **Set up regular backups** (see DEPLOYMENT_GUIDE.md)
4. **Configure firewall** to allow only necessary ports
5. **Monitor logs** regularly: `sudo journalctl -u spring-backend -f`

## Need Help?

See the full `DEPLOYMENT_GUIDE.md` for detailed information on:
- Production optimization
- Security best practices
- Advanced configuration
- Monitoring and maintenance
- Docker deployment
- And more!

---

**Quick Start Guide Version:** 1.0
