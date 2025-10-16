# Student Authentication API Documentation

## Overview

The Student Authentication API provides secure login functionality for students using their student ID and password. The system includes account lockout protection, default password detection, and comprehensive audit logging.

## Endpoints

### POST `/auth/student/login`

Authenticate a student with their student ID and password.

**Request Body:**
```json
{
  "student_id": "SCH-2025-00001",
  "password": "john.michael321"
}
```

**Response (Success):**
```json
{
  "success": true,
  "requires_password_change": true,
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400,
  "student": {
    "id": "student_object_id",
    "student_id": "SCH-2025-00001",
    "full_name": "John Doe",
    "email": "john.doe@school.com",
    "first_name": "John",
    "last_name": "Doe",
    "grade_level": "10",
    "status": "Active"
  }
}
```

**Response (Using Default Password):**
```json
{
  "success": true,
  "requires_password_change": true,
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400,
  "student": { ... }
}
```

**Response (Custom Password):**
```json
{
  "success": true,
  "requires_password_change": false,
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer",
  "expires_in": 86400,
  "student": { ... }
}
```

**Error Responses:**

401 Unauthorized:
```json
{
  "detail": "Invalid student ID or password"
}
```

403 Forbidden:
```json
{
  "detail": "Student account is not active"
}
```

429 Too Many Requests:
```json
{
  "detail": "Account locked due to too many failed login attempts. Try again in 15 minutes."
}
```

### GET `/auth/student/status/{student_id}`

Check the current status of a student account (admin endpoint).

**Response:**
```json
{
  "student_id": "SCH-2025-00001",
  "is_locked": false,
  "failed_login_attempts": 0,
  "last_login_at": "2024-01-15T10:30:00Z",
  "account_locked_until": null,
  "status": "Active",
  "password_changed": false
}
```

### POST `/auth/student/unlock/{student_id}`

Unlock a student account (admin endpoint).

**Request Body:**
```json
{
  "student_id": "SCH-2025-00001",
  "duration_minutes": 15,
  "reason": "Manual unlock"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Student account SCH-2025-00001 has been unlocked successfully"
}
```

### POST `/auth/student/lock/{student_id}`

Lock a student account (admin endpoint).

**Request Body:**
```json
{
  "student_id": "SCH-2025-00001",
  "duration_minutes": 30,
  "reason": "Security policy violation"
}
```

**Response:**
```json
{
  "success": true,
  "message": "Student account SCH-2025-00001 has been locked for 30 minutes"
}
```

### POST `/auth/student/logout`

Logout a student (client-side token deletion).

**Response:**
```json
{
  "success": true,
  "message": "Logout successful. Please delete your access token."
}
```

### GET `/auth/student/events/{student_id}`

Get authentication events for a student (admin endpoint).

**Query Parameters:**
- `limit`: Maximum number of events to return (default: 50)
- `offset`: Number of events to skip (default: 0)

**Response:**
```json
{
  "student_id": "SCH-2025-00001",
  "events": [
    {
      "_id": "event_id",
      "student_id": "SCH-2025-00001",
      "event_type": "login",
      "ip_address": "192.168.1.100",
      "user_agent": "Mozilla/5.0...",
      "success": true,
      "error_message": null,
      "session_id": "sess_abc123",
      "timestamp": "2024-01-15T10:30:00Z",
      "created_at": "2024-01-15T10:30:00Z"
    }
  ],
  "total_count": 25
}
```

## Security Features

### Account Lockout
- 5 failed login attempts trigger a 15-minute lockout
- Automatic unlock after timeout
- Failed attempt counter resets on successful login

### Default Password Detection
- Default format: `{firstname}.{grandfather_name}321`
- Case-insensitive comparison
- Forces password change on first login

### Rate Limiting
- 5 login attempts per minute per IP address
- Prevents brute force attacks

### Audit Logging
- All authentication events are logged
- Includes IP address, user agent, and timestamps
- Tracks successful and failed attempts

### Token Security
- JWT tokens with 24-hour expiration
- Student-specific claims
- Secure session management

## Integration Examples

### JavaScript/TypeScript (Frontend)

```typescript
// Student login
async function studentLogin(studentId: string, password: string) {
  try {
    const response = await fetch('/auth/student/login', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        student_id: studentId,
        password: password,
      }),
    });

    const data = await response.json();

    if (response.ok) {
      // Store token securely
      localStorage.setItem('student_token', data.access_token);

      // Check if password change is required
      if (data.requires_password_change) {
        // Redirect to password change form
        window.location.href = '/change-password';
      } else {
        // Redirect to student dashboard
        window.location.href = '/student/dashboard';
      }
    } else {
      // Handle error
      console.error('Login failed:', data.detail);
    }
  } catch (error) {
    console.error('Network error:', error);
  }
}

// Student logout
function studentLogout() {
  // Remove token from storage
  localStorage.removeItem('student_token');

  // Optional: Call logout endpoint for audit logging
  fetch('/auth/student/logout', {
    method: 'POST',
    headers: {
      'Authorization': `Bearer ${localStorage.getItem('student_token')}`,
    },
  });

  // Redirect to login page
  window.location.href = '/student/login';
}
```

### Python (Backend Integration)

```python
import requests

# Student login
def student_login(student_id: str, password: str) -> dict:
    response = requests.post(
        'http://localhost:8000/auth/student/login',
        json={
            'student_id': student_id,
            'password': password
        }
    )

    if response.status_code == 200:
        return response.json()
    else:
        raise Exception(f"Login failed: {response.json()['detail']}")

# Check account status
def get_student_status(student_id: str, admin_token: str) -> dict:
    response = requests.get(
        f'http://localhost:8000/auth/student/status/{student_id}',
        headers={
            'Authorization': f'Bearer {admin_token}'
        }
    )

    return response.json()
```

## Password Requirements

When students change their passwords, the following requirements apply:

- Minimum 8 characters
- At least one uppercase letter
- At least one lowercase letter
- At least one number
- At least one special character
- Minimum entropy of 40 bits
- No three or more repeated characters
- No common patterns or words

## Error Handling

The API returns appropriate HTTP status codes and descriptive error messages:

- `400` - Bad Request (invalid input)
- `401` - Unauthorized (invalid credentials)
- `403` - Forbidden (account inactive)
- `404` - Not Found (student doesn't exist)
- `429` - Too Many Requests (account locked)
- `422` - Unprocessable Entity (validation errors)
- `500` - Internal Server Error (unexpected errors)

## Testing

Run the test script to verify the authentication system:

```bash
cd backend
python test_student_auth.py
```

This will test:
- Password validation utilities
- Authentication service functionality
- JWT token generation and validation
- Account lockout mechanisms
- Audit logging