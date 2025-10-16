# Timetable 404 Error - Fixed

## 🐛 Problem

Frontend was getting **404 Not Found** errors when calling timetable endpoints:

```
❌ GET https://school.dablietech.club/api/timetable/time-slots → 404
❌ GET https://school.dablietech.club/api/timetable/entries → 404
❌ GET https://school.dablietech.club/api/timetable/rooms → 404
❌ GET https://school.dablietech.club/api/timetable/conflicts → 404
❌ GET https://school.dablietech.club/api/timetable/stats → 404
```

## 🔍 Root Cause

The timetable router was registered with the **wrong prefix** in `app/main.py`:

**Before (INCORRECT):**
```python
app.include_router(timetable.router, prefix="/timetable", tags=["timetable"])
```

This made endpoints available at:
- `/timetable/time-slots` ❌
- `/timetable/entries` ❌
- `/timetable/rooms` ❌

But the frontend and documentation specified:
- `/api/timetable/time-slots` ✅
- `/api/timetable/entries` ✅
- `/api/timetable/rooms` ✅

## ✅ Solution

Changed the router prefix from `/timetable` to `/api/timetable` to match the frontend integration guide:

**After (CORRECT):**
```python
app.include_router(timetable.router, prefix="/api/timetable", tags=["timetable"])
```

This aligns with the notifications router pattern which also uses the `/api` prefix:
```python
app.include_router(notifications.router, prefix="/api/notifications", tags=["notifications"])
```

## 📝 File Changed

- **File:** `app/main.py`
- **Line:** 144
- **Change:** `/timetable` → `/api/timetable`
- **Commit:** `afe565e`

## 🚀 How to Apply the Fix

### Option 1: Automated Script (Recommended)

```bash
cd /home/dtc/spring-of-knowledge-backend
./restart_and_test_timetable.sh
```

This script will:
1. Pull the latest changes from GitHub
2. Restart the backend service
3. Test all timetable endpoints
4. Show you the results

### Option 2: Manual Steps

```bash
# 1. Pull latest changes
cd /home/dtc/spring-of-knowledge-backend
git pull origin main

# 2. Restart the service
sudo systemctl restart spring-backend.service

# 3. Check service status
sudo systemctl status spring-backend.service

# 4. Test an endpoint (should return 401 instead of 404)
curl -I https://school.dablietech.club/api/timetable/time-slots
```

## 🧪 Verification

After restarting, test the endpoints. You should see:

**Before Fix:**
```
GET /api/timetable/time-slots → 404 Not Found ❌
```

**After Fix:**
```
GET /api/timetable/time-slots → 401 Unauthorized ✅
```

**Note:** `401 Unauthorized` is the CORRECT response because the endpoint exists but requires authentication. This confirms the route is properly registered.

## 📊 All Affected Endpoints (24 total)

Now accessible at `/api/timetable/*`:

### Time Slots (4 endpoints)
- ✅ `POST /api/timetable/time-slots` - Create time slot
- ✅ `GET /api/timetable/time-slots` - List time slots
- ✅ `PATCH /api/timetable/time-slots/{id}` - Update time slot
- ✅ `DELETE /api/timetable/time-slots/{id}` - Delete time slot

### Timetable Entries (5 endpoints)
- ✅ `POST /api/timetable/entries` - Create entry
- ✅ `GET /api/timetable/entries` - List entries
- ✅ `PATCH /api/timetable/entries/{id}` - Update entry
- ✅ `DELETE /api/timetable/entries/{id}` - Delete entry
- ✅ `POST /api/timetable/entries/bulk` - Bulk create

### Views (2 endpoints)
- ✅ `GET /api/timetable/class/{class_id}` - Class timetable view
- ✅ `GET /api/timetable/teacher/{teacher_id}` - Teacher timetable view

### Conflicts (2 endpoints)
- ✅ `GET /api/timetable/conflicts` - List conflicts
- ✅ `PATCH /api/timetable/conflicts/{id}/resolve` - Resolve conflict

### Rooms (2 endpoints)
- ✅ `POST /api/timetable/rooms` - Create room
- ✅ `GET /api/timetable/rooms` - List rooms

### Substitutions (3 endpoints)
- ✅ `POST /api/timetable/substitutions` - Create substitution
- ✅ `GET /api/timetable/substitutions` - List substitutions
- ✅ `PATCH /api/timetable/substitutions/{id}/approve` - Approve substitution

### Analytics (1 endpoint)
- ✅ `GET /api/timetable/stats` - Get statistics

### Calendar (1 endpoint)
- ✅ `POST /api/timetable/sync-to-calendar` - Sync to calendar

### Export (1 endpoint)
- ✅ `POST /api/timetable/export` - Export timetable

## 🔗 Related Documents

- **Frontend Integration Guide:** `TIMETABLE_FRONTEND_INTEGRATION_GUIDE.md`
- **Technical Summary:** `TIMETABLE_FIXES_SUMMARY.md`
- **Integration Readiness Report:** `TIMETABLE_INTEGRATION_READINESS_REPORT.md`

## 📌 Summary

**What was wrong:** Router prefix was `/timetable` instead of `/api/timetable`

**What was fixed:** Changed prefix to `/api/timetable` in `app/main.py` line 144

**What to do:** Run `./restart_and_test_timetable.sh` or manually restart the service

**Expected result:** Endpoints return `401 Unauthorized` instead of `404 Not Found`

---

**Status:** ✅ Fixed and committed (commit `afe565e`)

**Next step:** Restart the backend service to apply the fix
