# Backup System Fixes - 2025-10-11

## Issues Identified

### 1. TTL Index Conflict on `audit_logs` Collection
**Error:**
```
An equivalent index already exists with the same name but different options.
Requested index: { v: 2, key: { timestamp: 1 }, name: "timestamp_1", expireAfterSeconds: 220752000 }
Existing index: { v: 2, key: { timestamp: 1 }, name: "timestamp_1", expireAfterSeconds: 31536000 }
```

**Root Cause:**
- The audit logger was trying to create a TTL index with 7-year expiration (220752000 seconds)
- An existing index with 1-year expiration (31536000 seconds) was already present
- MongoDB doesn't allow changing TTL on existing indexes

**Solution:**
- Dropped the existing `timestamp_1` index
- Created new index with 7-year TTL (220752000 seconds)

### 2. Duplicate Backup Entries
**Symptoms:**
- Each automatic backup was creating 4 identical database entries
- All 4 entries pointed to the same physical backup file
- Backups were created within milliseconds of each other (e.g., 02:00:00.009, 02:00:00.010, 02:00:00.028, 02:00:00.029)

**Root Cause:**
- Service configured with `--workers 4` (4 uvicorn processes)
- Each worker process was initializing its own backup scheduler
- Singleton pattern only works within a single Python process, not across multiple processes
- All 4 schedulers triggered at the same time (02:00:00 daily)

**Solution:**
- Implemented distributed locking using MongoDB
- Added `scheduler_locks` collection to track which process owns the scheduler
- Modified `AdvancedBackupScheduler.start()` to:
  1. Check if lock exists in MongoDB
  2. Only start scheduler if lock can be acquired
  3. Skip initialization if another worker already has the lock
- Modified `AdvancedBackupScheduler.stop()` to release the lock
- Cleaned up 9 duplicate backup entries from database

## Files Modified

### 1. `/home/dtc/spring-of-knowledge-backend/app/services/advanced_backup_scheduler.py`

#### Changes in `start()` method:
```python
async def start(self):
    """Start the backup scheduler"""
    if self._is_running:
        print("⚠️  Backup scheduler already running")
        return

    try:
        # Check if another worker already has the scheduler running
        # Use MongoDB as a distributed lock
        lock_collection = self.db.scheduler_locks

        # Try to acquire lock
        lock_result = await lock_collection.find_one_and_update(
            {"lock_name": "backup_scheduler"},
            {
                "$setOnInsert": {
                    "lock_name": "backup_scheduler",
                    "acquired_at": datetime.utcnow(),
                    "pid": os.getpid(),
                    "hostname": os.uname().nodename
                }
            },
            upsert=True
        )

        # If lock already exists and is held by another process, don't start
        if lock_result and lock_result.get("pid") != os.getpid():
            print(f"⚠️  Backup scheduler already running in PID {lock_result.get('pid')}")
            print(f"   This worker (PID {os.getpid()}) will skip scheduler initialization")
            return

        print(f"🔒 Backup scheduler lock acquired by PID {os.getpid()}")

    except Exception as e:
        print(f"⚠️  Could not acquire scheduler lock: {e}")
        return
```

#### Changes in `stop()` method:
```python
async def stop(self):
    """Stop the backup scheduler"""
    if not self._is_running:
        print("⚠️  Backup scheduler not running")
        return

    try:
        self.scheduler.shutdown(wait=True)
        self._is_running = False

        # Release the distributed lock
        try:
            lock_collection = self.db.scheduler_locks
            await lock_collection.delete_one({
                "lock_name": "backup_scheduler",
                "pid": os.getpid()
            })
            print(f"🔓 Backup scheduler lock released by PID {os.getpid()}")
        except Exception as e:
            print(f"⚠️  Could not release scheduler lock: {e}")

        print("✅ Automatic backup scheduler stopped")
    except Exception as e:
        print(f"❌ Failed to stop backup scheduler: {str(e)}")
        raise
```

## Database Changes

### 1. Fixed TTL Index on `audit_logs`
```python
# Dropped old index
db.audit_logs.drop_index('timestamp_1')

# Created new index with 7-year TTL
db.audit_logs.create_index(
    [('timestamp', 1)],
    expireAfterSeconds=7 * 365 * 24 * 60 * 60,  # 7 years = 220752000 seconds
    name='timestamp_1'
)
```

### 2. Cleaned Up Duplicate Entries
- Removed 9 duplicate entries from `backup_logs` collection
- Kept one entry per physical backup file
- Files affected:
  - `backup_full_20251008_020000.json.gz` (4 entries → 1 entry)
  - `backup_full_20251009_020000.json.gz` (4 entries → 1 entry)
  - `backup_full_20251010_020000.json.gz` (4 entries → 1 entry)

## Verification

### Service Status
```bash
$ sudo systemctl status spring-backend.service
● spring-backend.service - Spring of Knowledge Backend API
     Active: active (running)
     Workers: 4 processes running
```

### Scheduler Logs
```
Oct 11 05:14:41 uvicorn[2225444]: 🔒 Backup scheduler lock acquired by PID 2225444
Oct 11 05:14:41 uvicorn[2225444]: ✅ Automatic backup scheduler started
Oct 11 05:14:41 uvicorn[2225446]: ⚠️  Backup scheduler already running in PID 2225444
Oct 11 05:14:41 uvicorn[2225446]:    This worker (PID 2225446) will skip scheduler initialization
Oct 11 05:14:41 uvicorn[2225445]: ⚠️  Backup scheduler already running in PID 2225444
Oct 11 05:14:41 uvicorn[2225445]:    This worker (PID 2225445) will skip scheduler initialization
Oct 11 05:15:11 uvicorn[2225447]: ⚠️  Backup scheduler already running in PID 2225444
Oct 11 05:15:11 uvicorn[2225447]:    This worker (PID 2225447) will skip scheduler initialization
```

**Result:** ✅ Only PID 2225444 is running the scheduler, other 3 workers skipped initialization

## Expected Behavior Going Forward

1. **Daily Backups**: Will run once per day at 02:00 UTC (not 4 times)
2. **No Index Conflicts**: Audit logger will successfully initialize with 7-year TTL
3. **No Duplicate Entries**: Only one backup log entry per backup file
4. **Multi-Worker Safe**: Distributed lock ensures only one scheduler runs across all workers

## Monitoring

To verify backups are working correctly:

```bash
# Check for new backups tomorrow at 02:00 UTC
ls -lh /home/dtc/spring-of-knowledge-backend/backups/

# Check database entries
python3 -c "
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os

async def check():
    client = AsyncIOMotorClient(os.getenv('MONGODB_URI'))
    db = client.spring_of_knowledge

    # Check for duplicates
    pipeline = [
        {'\$match': {'file_path': {'\$ne': None}}},
        {'\$group': {'_id': '\$file_path', 'count': {'\$sum': 1}}},
        {'\$match': {'count': {'\$gt': 1}}}
    ]

    duplicates = await db.backup_logs.aggregate(pipeline).to_list(None)
    print(f'Duplicate entries: {len(duplicates)}')

    client.close()

asyncio.run(check())
"

# Check scheduler lock
python3 -c "
import asyncio
from motor.motor_asyncio import AsyncIOMotorClient
import os

async def check():
    client = AsyncIOMotorClient(os.getenv('MONGODB_URI'))
    db = client.spring_of_knowledge

    lock = await db.scheduler_locks.find_one({'lock_name': 'backup_scheduler'})
    if lock:
        print(f'Scheduler lock held by PID {lock.get(\"pid\")} on {lock.get(\"hostname\")}')
    else:
        print('No scheduler lock found')

    client.close()

asyncio.run(check())
"
```

## Summary

✅ **Fixed TTL index conflict** - Changed from 1-year to 7-year retention
✅ **Fixed duplicate backups** - Implemented distributed locking across workers
✅ **Cleaned up database** - Removed 9 duplicate entries
✅ **Service restarted** - All 4 workers running correctly with single scheduler
✅ **Verified working** - Logs confirm only one scheduler is active
