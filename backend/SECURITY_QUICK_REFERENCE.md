# 🔐 Security Quick Reference

## 🚀 One-Command Secure Deployment

```bash
# Copy and edit environment
cp .env.production.example .env.production && nano .env.production

# Generate all secure keys
echo "JWT_SECRET_KEY=$(openssl rand -hex 32)"
echo "ENCRYPTION_KEY=$(python3 -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
echo "SESSION_SECRET=$(openssl rand -hex 32)"
echo "MONGO_ROOT_PASSWORD=$(openssl rand -base64 32)"

# Deploy
docker-compose -f docker-compose.secure.yml up -d

# Initialize
docker-compose -f docker-compose.secure.yml exec backend python3 populate_complete_rbac.py
docker-compose -f docker-compose.secure.yml exec backend python3 create_supersuperadmin_rbac.py
```

## 🔑 Security Features

| Feature | Protection Against | Status |
|---------|-------------------|--------|
| Rate Limiting | Brute force, DDoS | ✅ |
| Input Validation | SQL/NoSQL injection, XSS | ✅ |
| Security Headers | Clickjacking, MIME sniffing | ✅ |
| Data Encryption | Data breaches | ✅ |
| Audit Logging | Unauthorized access | ✅ |
| HTTPS/TLS | MitM attacks | ✅ |
| RBAC | Unauthorized access | ✅ |
| Container Hardening | Container breakout | ✅ |

## 📊 Monitoring Commands

```bash
# View security logs
docker-compose -f docker-compose.secure.yml logs -f backend | grep "CRITICAL\|EMERGENCY"

# Check failed logins
grep "login_failure" /var/lib/spring/logs/security_audit.log

# Monitor rate limits
grep "rate_limit_exceeded" /var/lib/spring/logs/security_audit.log

# System health
docker-compose -f docker-compose.secure.yml ps
curl https://yourdomain.com/health
```

## 🆘 Emergency Commands

```bash
# Stop all services
docker-compose -f docker-compose.secure.yml stop

# Block IP address
sudo ufw deny from <SUSPICIOUS_IP>

# Force logout all users
docker-compose -f docker-compose.secure.yml exec backend \
  python3 -c "from motor.motor_asyncio import AsyncIOMotorClient; \
  import asyncio; \
  asyncio.run(AsyncIOMotorClient('mongodb://localhost:27017').spring_of_knowledge.sessions.delete_many({}))"

# Restore from backup
# (See SECURE_DEPLOYMENT_GUIDE.md for full procedure)
```

## ✅ Daily Security Checklist

- [ ] Review security audit logs
- [ ] Check failed login attempts
- [ ] Monitor system resources
- [ ] Verify backups completed
- [ ] Check for suspicious IPs

## 📞 Security Contacts

- **Email:** security@yourdomain.com
- **Emergency:** [Phone Number]
- **Documentation:** See SECURITY.md

## 🔗 Quick Links

- [Full Security Guide](./SECURITY.md)
- [Deployment Guide](./SECURE_DEPLOYMENT_GUIDE.md)
- [Security README](./README_SECURITY.md)
- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
