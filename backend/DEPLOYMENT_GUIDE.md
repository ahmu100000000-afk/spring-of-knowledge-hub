# Spring of Knowledge Backend - Deployment Guide

## Table of Contents
1. [Prerequisites](#prerequisites)
2. [Quick Deployment (Automated)](#quick-deployment-automated)
3. [Manual Deployment](#manual-deployment)
4. [Production Deployment](#production-deployment)
5. [Troubleshooting](#troubleshooting)
6. [Maintenance](#maintenance)

---

## Prerequisites

### System Requirements
- **Operating System**: Linux (Ubuntu 20.04+ recommended), macOS, or Windows Server
- **Python**: 3.8 or higher
- **MongoDB**: 4.4 or higher
- **RAM**: Minimum 2GB (4GB+ recommended for production)
- **Disk Space**: Minimum 10GB

### Required Software
```bash
# Ubuntu/Debian
sudo apt update
sudo apt install python3 python3-pip python3-venv mongodb git

# CentOS/RHEL
sudo yum install python3 python3-pip mongodb-org git

# macOS (using Homebrew)
brew install python mongodb git
```

### Network Requirements
- Port 8000 (or your chosen port) open for API access
- Port 27017 open for MongoDB (localhost only recommended)
- Outbound internet access for installing Python packages

---

## Quick Deployment (Automated)

The automated deployment script handles everything for you:

### Step 1: Clone the Repository
```bash
# Clone the repository
git clone https://github.com/yourusername/spring-of-knowledge-hub.git
cd spring-of-knowledge-hub/backend
```

### Step 2: Run the Deployment Script
```bash
# Basic deployment with default credentials
python3 deploy.py

# Custom admin credentials
python3 deploy.py --admin-email admin@yourschool.com --admin-password YourSecurePassword123
```

### Step 3: Start the Server
```bash
# Development mode
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production mode
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### What the Script Does:
✅ Checks system requirements (Python 3.8+, MongoDB)
✅ Creates and configures .env file
✅ Sets up Python virtual environment
✅ Installs all dependencies
✅ Populates all permissions (200+ permissions)
✅ Creates all default roles (superadmin, admin, teacher, student, parent)
✅ Creates superadmin account
✅ Verifies deployment success

---

## Manual Deployment

If you prefer manual control or the automated script fails:

### Step 1: Prepare the Environment

```bash
# Navigate to backend directory
cd spring-of-knowledge-hub/backend

# Create virtual environment
python3 -m venv venv

# Activate virtual environment
# On Linux/macOS:
source venv/bin/activate
# On Windows:
venv\Scripts\activate

# Upgrade pip
pip install --upgrade pip

# Install dependencies
pip install -r requirements.txt
```

### Step 2: Configure Environment Variables

```bash
# Copy example environment file
cp .env.example .env

# Edit .env file
nano .env
```

**Required Environment Variables:**
```env
# MongoDB Configuration
MONGODB_URI=mongodb://localhost:27017
DATABASE_NAME=spring_of_knowledge

# Security
SECRET_KEY=your-super-secret-key-change-this-to-random-string
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=30

# CORS
CORS_ORIGINS=["http://localhost:3000","http://localhost:8080","https://yourdomain.com"]

# File Upload
MAX_UPLOAD_SIZE=10485760
UPLOAD_DIR=uploads
```

**Generate a Secure SECRET_KEY:**
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

### Step 3: Start MongoDB

```bash
# Check if MongoDB is running
sudo systemctl status mongod

# Start MongoDB if not running
sudo systemctl start mongod

# Enable MongoDB to start on boot
sudo systemctl enable mongod
```

### Step 4: Populate RBAC System

```bash
# Populate all permissions and roles
python3 populate_complete_rbac.py
```

### Step 5: Create Superadmin Account

```bash
# Create superadmin with custom credentials
python3 create_supersuperadmin_rbac.py --email admin@yourschool.com --password SecurePass123

# Or use default credentials
python3 create_supersuperadmin_rbac.py
```

### Step 6: Start the Server

```bash
# Development mode (with auto-reload)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Production mode (4 workers)
uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 4
```

### Step 7: Verify Deployment

```bash
# Test API health
curl http://localhost:8000/health

# Test authentication
curl -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"admin@yourschool.com","password":"SecurePass123"}'
```

---

## Production Deployment

### Using Systemd (Recommended for Linux)

#### Step 1: Create Service File

```bash
sudo nano /etc/systemd/system/spring-backend.service
```

**Service File Content:**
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

# Security
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/www/spring-backend/uploads

[Install]
WantedBy=multi-user.target
```

#### Step 2: Deploy Application

```bash
# Create application directory
sudo mkdir -p /var/www/spring-backend
sudo chown -R www-data:www-data /var/www/spring-backend

# Copy application files
sudo cp -r /path/to/backend/* /var/www/spring-backend/

# Set up virtual environment
cd /var/www/spring-backend
sudo -u www-data python3 -m venv venv
sudo -u www-data venv/bin/pip install -r requirements.txt

# Run deployment script
sudo -u www-data venv/bin/python3 deploy.py --admin-email admin@yourschool.com --admin-password SecurePass123
```

#### Step 3: Start and Enable Service

```bash
# Reload systemd
sudo systemctl daemon-reload

# Start the service
sudo systemctl start spring-backend

# Enable service to start on boot
sudo systemctl enable spring-backend

# Check service status
sudo systemctl status spring-backend

# View logs
sudo journalctl -u spring-backend -f
```

### Using Nginx as Reverse Proxy

#### Install Nginx
```bash
sudo apt install nginx
```

#### Configure Nginx
```bash
sudo nano /etc/nginx/sites-available/spring-backend
```

**Nginx Configuration:**
```nginx
server {
    listen 80;
    server_name api.yourschool.com;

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

#### Enable Configuration
```bash
# Create symbolic link
sudo ln -s /etc/nginx/sites-available/spring-backend /etc/nginx/sites-enabled/

# Test configuration
sudo nginx -t

# Restart Nginx
sudo systemctl restart nginx
```

### SSL/TLS with Let's Encrypt

```bash
# Install Certbot
sudo apt install certbot python3-certbot-nginx

# Obtain SSL certificate
sudo certbot --nginx -d api.yourschool.com

# Auto-renewal is configured automatically
# Test renewal
sudo certbot renew --dry-run
```

### Using Docker (Optional)

#### Create Dockerfile
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY . .

# Create uploads directory
RUN mkdir -p uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
```

#### Create docker-compose.yml
```yaml
version: '3.8'

services:
  backend:
    build: .
    ports:
      - "8000:8000"
    environment:
      - MONGODB_URI=mongodb://mongodb:27017
      - DATABASE_NAME=spring_of_knowledge
      - SECRET_KEY=${SECRET_KEY}
    volumes:
      - ./uploads:/app/uploads
    depends_on:
      - mongodb
    restart: unless-stopped

  mongodb:
    image: mongo:6.0
    ports:
      - "27017:27017"
    volumes:
      - mongodb_data:/data/db
    restart: unless-stopped

volumes:
  mongodb_data:
```

#### Deploy with Docker
```bash
# Build and start
docker-compose up -d

# View logs
docker-compose logs -f backend

# Run deployment script in container
docker-compose exec backend python3 deploy.py
```

---

## Troubleshooting

### MongoDB Connection Issues

```bash
# Check MongoDB status
sudo systemctl status mongod

# Check MongoDB logs
sudo tail -f /var/log/mongodb/mongod.log

# Test MongoDB connection
mongosh

# If connection refused, check if MongoDB is bound to correct interface
sudo nano /etc/mongod.conf
# Ensure: bindIp: 127.0.0.1
```

### Permission Errors

```bash
# Fix file permissions
sudo chown -R www-data:www-data /var/www/spring-backend
sudo chmod -R 755 /var/www/spring-backend
sudo chmod -R 777 /var/www/spring-backend/uploads
```

### Port Already in Use

```bash
# Find process using port 8000
sudo lsof -i :8000

# Kill the process
sudo kill -9 <PID>
```

### Python Module Not Found

```bash
# Ensure virtual environment is activated
source venv/bin/activate

# Reinstall dependencies
pip install -r requirements.txt

# Check installed packages
pip list
```

### JWT Token Errors

```bash
# Ensure SECRET_KEY is set in .env
grep SECRET_KEY .env

# Generate new secret key if needed
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

### CORS Errors

Update CORS_ORIGINS in .env:
```env
CORS_ORIGINS=["http://localhost:3000","https://yourdomain.com"]
```

---

## Maintenance

### Backup Database

```bash
# Create backup directory
mkdir -p /backups/mongodb

# Backup database
mongodump --db spring_of_knowledge --out /backups/mongodb/$(date +%Y%m%d)

# Restore database
mongorestore --db spring_of_knowledge /backups/mongodb/20240101/spring_of_knowledge
```

### Update Application

```bash
# Pull latest changes
cd /var/www/spring-backend
sudo -u www-data git pull

# Install new dependencies
sudo -u www-data venv/bin/pip install -r requirements.txt

# Restart service
sudo systemctl restart spring-backend
```

### Monitor Logs

```bash
# View systemd logs
sudo journalctl -u spring-backend -f

# View Nginx logs
sudo tail -f /var/log/nginx/access.log
sudo tail -f /var/log/nginx/error.log

# View application logs (if configured)
tail -f /var/www/spring-backend/logs/app.log
```

### Monitor System Resources

```bash
# Check CPU and memory usage
htop

# Check disk usage
df -h

# Check MongoDB stats
mongosh
> use spring_of_knowledge
> db.stats()
```

### Rotate Logs

```bash
sudo nano /etc/logrotate.d/spring-backend
```

```
/var/www/spring-backend/logs/*.log {
    daily
    rotate 30
    compress
    delaycompress
    notifempty
    create 0644 www-data www-data
    sharedscripts
    postrotate
        systemctl reload spring-backend > /dev/null 2>&1 || true
    endscript
}
```

---

## Security Best Practices

1. **Change default passwords immediately after deployment**
2. **Use strong SECRET_KEY (at least 32 characters)**
3. **Enable firewall and allow only necessary ports**
4. **Use HTTPS in production (SSL/TLS)**
5. **Keep MongoDB on localhost (do not expose to internet)**
6. **Regularly update system packages and Python dependencies**
7. **Implement rate limiting (e.g., using Nginx or application-level)**
8. **Regular database backups**
9. **Monitor logs for suspicious activity**
10. **Use environment variables for sensitive configuration**

---

## Performance Optimization

### Increase Uvicorn Workers

```bash
# Calculate optimal workers: (2 × CPU cores) + 1
nproc  # Check number of CPU cores

# Start with optimal workers
uvicorn app.main:app --workers 8 --host 0.0.0.0 --port 8000
```

### MongoDB Indexing

Indexes are automatically created by the application on startup. Verify with:

```bash
mongosh
> use spring_of_knowledge
> db.users.getIndexes()
> db.students.getIndexes()
```

### Enable Gzip Compression in Nginx

Add to nginx configuration:
```nginx
gzip on;
gzip_types text/plain application/json application/javascript text/css;
gzip_min_length 1000;
```

---

## Support

For issues or questions:
- Check logs first: `sudo journalctl -u spring-backend -f`
- Review this guide's troubleshooting section
- Contact system administrator

---

**Deployment Guide Version:** 1.0
**Last Updated:** January 2025
