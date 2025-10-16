# Production Setup Commands - Quick Reference

## 🚀 Automated Setup (Recommended)

Run these commands on your server to set everything up automatically:

```bash
# 1. Navigate to backend directory
cd ~/spring-of-knowledge-backend

# 2. Make sure you have the latest files
# (Upload the files if needed: spring-backend.service, nginx-spring-backend.conf, setup-production.sh)

# 3. Make setup script executable
chmod +x setup-production.sh

# 4. Run the setup script as root
sudo bash setup-production.sh
```

This script will:
- ✅ Install and configure Nginx
- ✅ Configure firewall
- ✅ Install Certbot
- ✅ Obtain SSL certificate for school.dablietech.club
- ✅ Set up systemd service
- ✅ Start the backend service
- ✅ Verify everything is working

## 📝 Manual Setup (If you prefer step-by-step)

### Step 1: Update CORS in backend .env

```bash
cd ~/spring-of-knowledge-backend
nano .env
```

Update this line:
```env
ALLOWED_ORIGINS=https://school.dablietech.club,http://localhost:8080,http://127.0.0.1:8080
```

Save and exit (Ctrl+X, Y, Enter)

### Step 2: Install Nginx

```bash
sudo apt update
sudo apt install nginx -y
sudo systemctl enable nginx
sudo systemctl start nginx
```

### Step 3: Configure Firewall

```bash
sudo ufw allow 'Nginx Full'
sudo ufw allow 22/tcp
sudo ufw status
```

### Step 4: Set up Nginx Configuration

```bash
sudo cp ~/spring-of-knowledge-backend/nginx-spring-backend.conf /etc/nginx/sites-available/spring-backend
sudo ln -s /etc/nginx/sites-available/spring-backend /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t
sudo systemctl reload nginx
```

### Step 5: Install SSL Certificate

```bash
sudo apt install certbot python3-certbot-nginx -y
sudo certbot --nginx -d school.dablietech.club
```

Follow the prompts:
1. Enter your email
2. Agree to terms
3. Choose email sharing preference

### Step 6: Set up Systemd Service

```bash
# Stop any running uvicorn
pkill -f uvicorn

# Copy service file
sudo cp ~/spring-of-knowledge-backend/spring-backend.service /etc/systemd/system/

# Reload systemd and start service
sudo systemctl daemon-reload
sudo systemctl enable spring-backend
sudo systemctl start spring-backend

# Check status
sudo systemctl status spring-backend
```

## 🔍 Verification Commands

### Check Backend Service
```bash
sudo systemctl status spring-backend
```

### Check Nginx
```bash
sudo systemctl status nginx
sudo nginx -t
```

### Test Backend Locally
```bash
curl http://127.0.0.1:8000/health
```

### Test Backend via HTTPS
```bash
curl https://school.dablietech.club/health
```

### View Backend Logs
```bash
# Real-time logs
sudo journalctl -u spring-backend -f

# Last 50 lines
sudo journalctl -u spring-backend -n 50
```

### View Nginx Logs
```bash
# Access logs
sudo tail -f /var/log/nginx/school-backend-access.log

# Error logs
sudo tail -f /var/log/nginx/school-backend-error.log
```

## 🔧 Management Commands

### Restart Backend
```bash
sudo systemctl restart spring-backend
```

### Stop Backend
```bash
sudo systemctl stop spring-backend
```

### Start Backend
```bash
sudo systemctl start spring-backend
```

### Reload Nginx (without downtime)
```bash
sudo systemctl reload nginx
```

### Restart Nginx
```bash
sudo systemctl restart nginx
```

## 🔐 SSL Certificate Management

### Check Certificate Status
```bash
sudo certbot certificates
```

### Test Auto-Renewal
```bash
sudo certbot renew --dry-run
```

### Force Renewal
```bash
sudo certbot renew
```

### Check Renewal Timer
```bash
sudo systemctl status certbot.timer
```

## 🐛 Troubleshooting Commands

### Backend Not Starting
```bash
# Check service status
sudo systemctl status spring-backend

# Check logs
sudo journalctl -u spring-backend -n 100 --no-pager

# Check if port 8000 is in use
sudo netstat -tulpn | grep 8000

# Check if virtual environment exists
ls -la ~/spring-of-knowledge-backend/venv

# Manually test backend
cd ~/spring-of-knowledge-backend
source venv/bin/activate
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 502 Bad Gateway
```bash
# Check if backend is running
sudo systemctl status spring-backend
ps aux | grep uvicorn

# Check Nginx error logs
sudo tail -f /var/log/nginx/school-backend-error.log

# Check if backend responds locally
curl http://127.0.0.1:8000/health
```

### DNS/SSL Issues
```bash
# Check DNS resolution
nslookup school.dablietech.club
dig school.dablietech.club

# Ping the domain
ping school.dablietech.club

# Check SSL certificate
sudo certbot certificates

# Test HTTPS
curl -v https://school.dablietech.club/health
```

### CORS Errors
```bash
# Check backend .env
cd ~/spring-of-knowledge-backend
cat .env | grep ALLOWED_ORIGINS

# Update if needed
nano .env

# Restart backend after changes
sudo systemctl restart spring-backend
```

## 📊 Monitoring Commands

### System Resource Usage
```bash
# CPU and Memory
htop

# Disk usage
df -h

# Check MongoDB
sudo systemctl status mongod
```

### Active Connections
```bash
# Check connections to backend
sudo netstat -an | grep 8000

# Check Nginx connections
sudo netstat -an | grep 443
```

### Process Information
```bash
# Backend process
ps aux | grep uvicorn

# Nginx processes
ps aux | grep nginx
```

## 🔄 Update/Redeploy Commands

When you need to deploy new code:

```bash
# 1. Navigate to backend
cd ~/spring-of-knowledge-backend

# 2. Pull latest code (if using git)
git pull

# 3. Update dependencies if needed
source venv/bin/activate
pip install -r requirements.txt

# 4. Restart backend
sudo systemctl restart spring-backend

# 5. Check status
sudo systemctl status spring-backend

# 6. Monitor logs
sudo journalctl -u spring-backend -f
```

## 🗄️ Database Commands

### MongoDB Status
```bash
sudo systemctl status mongod
```

### MongoDB Logs
```bash
sudo tail -f /var/log/mongodb/mongod.log
```

### Connect to MongoDB Shell
```bash
mongosh
```

### Create Backup
```bash
mongodump --db spring_of_knowledge --out ~/backups/$(date +%Y%m%d)
```

### Restore Backup
```bash
mongorestore --db spring_of_knowledge ~/backups/20241007/spring_of_knowledge
```

## 📦 File Locations

- **Backend Directory:** `/home/dtc/spring-of-knowledge-backend`
- **Systemd Service:** `/etc/systemd/system/spring-backend.service`
- **Nginx Config:** `/etc/nginx/sites-available/spring-backend`
- **SSL Certificates:** `/etc/letsencrypt/live/school.dablietech.club/`
- **Nginx Access Log:** `/var/log/nginx/school-backend-access.log`
- **Nginx Error Log:** `/var/log/nginx/school-backend-error.log`
- **Backend Logs:** Use `sudo journalctl -u spring-backend`

## 🎯 Quick Health Check

Run this command to check everything at once:

```bash
echo "=== Backend Service ===" && \
sudo systemctl is-active spring-backend && \
echo "=== Nginx ===" && \
sudo systemctl is-active nginx && \
echo "=== MongoDB ===" && \
sudo systemctl is-active mongod && \
echo "=== Backend Response ===" && \
curl -s http://127.0.0.1:8000/health && \
echo "" && \
echo "=== HTTPS Response ===" && \
curl -s https://school.dablietech.club/health
```

---

**Quick Start:** Just run `sudo bash setup-production.sh` from `~/spring-of-knowledge-backend`!
