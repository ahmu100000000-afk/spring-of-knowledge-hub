# Enable MongoDB Authentication

## Security Task: MongoDB Authentication

**Priority**: Medium (Optional)
**Status**: Requires server-side configuration
**Impact**: Prevents unauthorized direct access to MongoDB database

## Current State

The MongoDB instance is currently running without authentication enabled. This means anyone with network access to the MongoDB port (27017) can connect and access/modify data.

## Steps to Enable MongoDB Authentication

### 1. Create MongoDB Admin User

Connect to MongoDB and create an admin user:

```bash
# Connect to MongoDB shell
mongosh

# Switch to admin database
use admin

# Create admin user
db.createUser({
  user: "admin",
  pwd: passwordPrompt(),  // Will prompt for password
  roles: [
    { role: "userAdminAnyDatabase", db: "admin" },
    { role: "readWriteAnyDatabase", db: "admin" }
  ]
})

# Exit mongosh
exit
```

**Security Recommendation**: Use a strong password (minimum 20 characters, mix of uppercase, lowercase, numbers, and special characters)

### 2. Create Application-Specific User

Create a dedicated user for the Spring of Knowledge application:

```bash
# Connect to MongoDB shell
mongosh

# Switch to your application database
use spring_of_knowledge

# Create application user
db.createUser({
  user: "spring_app_user",
  pwd: passwordPrompt(),  // Will prompt for password
  roles: [
    { role: "readWrite", db: "spring_of_knowledge" }
  ]
})

# Exit mongosh
exit
```

### 3. Enable Authentication in MongoDB Configuration

Edit the MongoDB configuration file:

```bash
sudo nano /etc/mongod.conf
```

Add or modify the security section:

```yaml
security:
  authorization: enabled
```

### 4. Restart MongoDB Service

```bash
sudo systemctl restart mongod

# Verify MongoDB is running
sudo systemctl status mongod
```

### 5. Update Application Configuration

Update the `.env` file in the Spring of Knowledge backend:

```bash
# Before (current):
MONGODB_URL=mongodb://localhost:27017/spring_of_knowledge

# After (with authentication):
MONGODB_URL=mongodb://spring_app_user:<password>@localhost:27017/spring_of_knowledge?authSource=spring_of_knowledge
```

Replace `<password>` with the password you created in step 2.

**IMPORTANT**: Ensure the `.env` file has secure permissions:
```bash
chmod 600 .env
```

### 6. Test the Connection

Restart the application and verify it can connect:

```bash
# If using systemd service
sudo systemctl restart spring-of-knowledge

# Or if running directly
source venv/bin/activate
uvicorn app.main:app --reload
```

Check the logs for any authentication errors.

## Verification

Test that authentication is working:

```bash
# This should FAIL (no authentication)
mongosh mongodb://localhost:27017/spring_of_knowledge

# This should SUCCEED (with authentication)
mongosh mongodb://spring_app_user:<password>@localhost:27017/spring_of_knowledge?authSource=spring_of_knowledge
```

## Security Benefits

- **Prevents unauthorized access**: Only authenticated users can access MongoDB
- **Principle of least privilege**: Application user only has access to its specific database
- **Defense in depth**: Even if firewall rules are misconfigured, authentication provides protection
- **Audit trail**: Authentication enables better logging of database access

## Rollback Plan

If issues occur, you can disable authentication temporarily:

1. Edit `/etc/mongod.conf` and comment out the security section
2. Restart MongoDB: `sudo systemctl restart mongod`
3. Investigate and fix the issue
4. Re-enable authentication

## Additional Recommendations

1. **Network Security**: Ensure MongoDB port (27017) is not exposed to the internet
   ```bash
   sudo ufw status
   # MongoDB should only be accessible from localhost or specific IPs
   ```

2. **Connection String Security**: Never commit the `.env` file with credentials to version control

3. **Regular Password Rotation**: Change the MongoDB password periodically (every 90 days)

4. **TLS/SSL**: For production, enable TLS for MongoDB connections

5. **Monitoring**: Set up alerts for failed authentication attempts

## References

- [MongoDB Security Checklist](https://www.mongodb.com/docs/manual/administration/security-checklist/)
- [MongoDB Authentication](https://www.mongodb.com/docs/manual/core/authentication/)
- [Enable Access Control](https://www.mongodb.com/docs/manual/tutorial/enable-authentication/)
