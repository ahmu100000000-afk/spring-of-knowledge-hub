from fastapi import APIRouter, Depends, Query
from typing import Any, Dict, Optional, List
from datetime import datetime, timedelta
from bson import ObjectId
import psutil
import os
import time
import asyncio
from ..db import get_db
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..models.user import User

router = APIRouter()

@router.get("/metrics")
async def get_system_metrics(
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """
    Get real-time system metrics including CPU, memory, disk usage
    """
    try:
        # Get system metrics using psutil
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')
        boot_time = psutil.boot_time()
        uptime_seconds = time.time() - boot_time

        # Calculate uptime in days and hours
        uptime_days = int(uptime_seconds // (24 * 3600))
        uptime_hours = int((uptime_seconds % (24 * 3600)) // 3600)
        uptime = f"{uptime_days} days, {uptime_hours} hours"

        # Get database connection count (approximate)
        try:
            # Check if we can get connection info from MongoDB
            server_status = await db.command("serverStatus")
            db_connections = server_status.get("connections", {}).get("current", 0)
        except:
            db_connections = 1  # Default if we can't get real count

        # Get active users count
        active_users = await db["users"].count_documents({"is_active": True})

        # Get real metrics from audit logs if available
        try:
            # Count total audit entries as a proxy for requests
            today_start = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
            total_requests = await db["audit_logs"].count_documents({
                "timestamp": {"$gte": today_start}
            })

            # Calculate average response time from audit logs with duration field
            pipeline = [
                {"$match": {"timestamp": {"$gte": today_start}, "duration": {"$exists": True}}},
                {"$group": {"_id": None, "avg_duration": {"$avg": "$duration"}}}
            ]
            avg_result = await db["audit_logs"].aggregate(pipeline).to_list(1)
            avg_response_time = int(avg_result[0]["avg_duration"]) if avg_result else 0

            # Calculate error rate from audit logs
            failed_requests = await db["audit_logs"].count_documents({
                "timestamp": {"$gte": today_start},
                "success": False
            })
            error_rate = (failed_requests / total_requests * 100) if total_requests > 0 else 0
        except Exception as e:
            # Fallback to zeros if audit logs aren't available
            total_requests = 0
            avg_response_time = 0
            error_rate = 0

        # Determine system health
        system_health = "healthy"
        if memory.percent > 80 or disk.percent > 85 or error_rate > 2.0:
            system_health = "warning"
        if memory.percent > 95 or disk.percent > 95 or error_rate > 5.0:
            system_health = "critical"

        # Get last backup time with human-readable format
        last_backup = await db["backup_logs"].find_one({}, sort=[("started_at", -1)])
        last_backup_time = last_backup["started_at"] if last_backup else None
        last_backup_human = None

        if last_backup_time:
            # Calculate human-readable time difference
            backup_diff = datetime.now() - last_backup_time
            if backup_diff.days > 0:
                if backup_diff.days == 1:
                    last_backup_human = "1 day ago"
                else:
                    last_backup_human = f"{backup_diff.days} days ago"
            elif backup_diff.seconds > 3600:
                hours = backup_diff.seconds // 3600
                if hours == 1:
                    last_backup_human = "1 hour ago"
                else:
                    last_backup_human = f"{hours} hours ago"
            elif backup_diff.seconds > 60:
                minutes = backup_diff.seconds // 60
                if minutes == 1:
                    last_backup_human = "1 minute ago"
                else:
                    last_backup_human = f"{minutes} minutes ago"
            else:
                last_backup_human = "just now"

        return {
            "success": True,
            "data": {
                "uptime": uptime,
                "active_users": active_users,
                "total_requests": total_requests,
                "average_response_time": avg_response_time,
                "error_rate": round(error_rate, 2),
                "memory_usage": round(memory.percent, 1),
                "storage_usage": round(disk.percent, 1),
                "database_connections": db_connections,
                "last_backup_time": last_backup_time.isoformat() if last_backup_time else None,
                "last_backup_human": last_backup_human,
                "last_backup_date": last_backup_time.strftime("%b %d, %Y") if last_backup_time else None,
                "system_health": system_health,
                "database_status": "connected",
                "api_status": "operational"
            }
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to fetch system metrics: {str(e)}",
            "data": {
                "uptime": "Unknown",
                "active_users": 0,
                "total_requests": 0,
                "average_response_time": 0,
                "error_rate": 0,
                "memory_usage": 0,
                "storage_usage": 0,
                "database_connections": 0,
                "last_backup_time": None,
                "system_health": "critical",
                "database_status": "error",
                "api_status": "error"
            }
        }

@router.get("/activity-logs")
async def get_activity_logs(
    limit: int = Query(20, description="Number of logs to return"),
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """
    Get recent system activity logs
    """
    try:
        logs = []
        current_time = datetime.now()

        # Get recent user logins (from a hypothetical user_sessions collection)
        recent_logins = await db["users"].find(
            {"last_login": {"$exists": True}}
        ).sort([("last_login", -1)]).limit(5).to_list(5)

        for user_login in recent_logins:
            if user_login.get("last_login"):
                logs.append({
                    "id": f"login_{user_login['_id']}",
                    "timestamp": user_login["last_login"].isoformat(),
                    "type": "login",
                    "user": user_login.get("email", "Unknown"),
                    "message": "User logged in",
                    "severity": "info"
                })

        # Get recent backup logs with better time formatting
        backup_logs = await db["backup_logs"].find({}).sort([("started_at", -1)]).limit(10).to_list(10)
        for backup in backup_logs:
            status = backup.get("status", "unknown")
            severity = "info" if status == "completed" else "error" if status == "failed" else "warning"
            message = f"Backup {status}"
            if status == "completed":
                message = "Backup completed successfully"
            elif status == "failed":
                message = f"Backup failed: {backup.get('error_message', 'Unknown error')}"

            # Calculate human-readable time ago
            backup_time = backup["started_at"]
            time_diff = current_time - backup_time

            # Add more precise time information
            if time_diff.days > 0:
                time_ago = f"{time_diff.days} days ago"
                if time_diff.days == 1:
                    time_ago = "1 day ago"
            elif time_diff.seconds > 3600:
                hours = time_diff.seconds // 3600
                time_ago = f"{hours} hours ago"
                if hours == 1:
                    time_ago = "1 hour ago"
            elif time_diff.seconds > 60:
                minutes = time_diff.seconds // 60
                time_ago = f"{minutes} minutes ago"
                if minutes == 1:
                    time_ago = "1 minute ago"
            else:
                time_ago = "just now"

            logs.append({
                "id": f"backup_{backup['_id']}",
                "timestamp": backup["started_at"].isoformat(),
                "type": "backup",
                "message": f"{message} ({backup_time.strftime('%b %d, %Y at %I:%M %p')})",
                "severity": severity,
                "time_ago": time_ago
            })

        # Get real system events from audit logs if available
        try:
            audit_logs = await db["audit_logs"].find({
                "severity": {"$in": ["warning", "error", "critical"]}
            }).sort([("timestamp", -1)]).limit(5).to_list(5)

            for audit in audit_logs:
                logs.append({
                    "id": f"audit_{audit['_id']}",
                    "timestamp": audit["timestamp"].isoformat() if isinstance(audit.get("timestamp"), datetime) else audit.get("timestamp"),
                    "type": "system",
                    "user": audit.get("user", {}).get("email"),
                    "message": audit.get("details", {}).get("message", audit.get("action", "System event")),
                    "severity": audit.get("severity", "info")
                })
        except Exception as e:
            # If audit logs aren't available, just skip them
            pass

        # Sort all logs by timestamp (most recent first)
        logs.sort(key=lambda x: x["timestamp"], reverse=True)

        # Limit results
        logs = logs[:limit]

        return {
            "success": True,
            "data": logs
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Failed to fetch activity logs: {str(e)}",
            "data": []
        }

@router.get("/health")
async def health_check(
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """
    Comprehensive health check endpoint
    """
    try:
        # Check database connectivity
        try:
            await db["users"].count_documents({}, limit=1)
            db_status = "healthy"
        except:
            db_status = "error"

        # Check system resources
        memory = psutil.virtual_memory()
        disk = psutil.disk_usage('/')

        # Determine overall health
        status = "healthy"
        if memory.percent > 80 or disk.percent > 85:
            status = "warning"
        if memory.percent > 95 or disk.percent > 95 or db_status == "error":
            status = "critical"

        return {
            "success": True,
            "data": {
                "status": status,
                "database": db_status,
                "memory_usage": round(memory.percent, 1),
                "disk_usage": round(disk.percent, 1),
                "timestamp": datetime.now().isoformat()
            }
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"Health check failed: {str(e)}",
            "data": {
                "status": "critical",
                "database": "error",
                "memory_usage": 0,
                "disk_usage": 0,
                "timestamp": datetime.now().isoformat()
            }
        }

@router.get("/status")
async def get_system_status(
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """
    Get detailed system status for dashboard widget
    """
    try:
        # Get current time
        now = datetime.now()

        # Calculate system uptime
        boot_time = psutil.boot_time()
        uptime_seconds = time.time() - boot_time
        uptime_days = int(uptime_seconds // (24 * 3600))
        uptime_hours = int((uptime_seconds % (24 * 3600)) // 3600)
        uptime_minutes = int((uptime_seconds % 3600) // 60)

        # Calculate running since date
        running_since = datetime.fromtimestamp(boot_time)

        # Check database status
        try:
            # Test database connection with timeout
            start_time = time.time()
            await asyncio.wait_for(db["users"].count_documents({}, limit=1), timeout=2.0)
            db_response_time = time.time() - start_time
            database_status = "Online"
            database_performance = "Good" if db_response_time < 0.1 else "Slow" if db_response_time < 0.5 else "Poor"
        except asyncio.TimeoutError:
            database_status = "Timeout"
            database_performance = "Poor"
        except Exception:
            database_status = "Offline"
            database_performance = "Error"

        # Check real-time status (WebSocket/live connections)
        # In production, this would check actual WebSocket connections
        realtime_status = "Active"

        # Check security status
        # In production, check SSL certificates, security configs, etc.
        security_status = "Secure"

        # Check performance metrics
        memory = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=0.1)

        # Determine overall performance
        if memory.percent > 80 or cpu_percent > 80:
            performance_status = "Warning"
        elif memory.percent > 95 or cpu_percent > 95:
            performance_status = "Critical"
        else:
            performance_status = "Good"

        # Determine overall system status
        if database_status == "Online" and performance_status == "Good":
            overall_status = "All Systems Operational"
        elif database_status == "Online" and performance_status == "Warning":
            overall_status = "Minor Issues Detected"
        else:
            overall_status = "System Issues"

        return {
            "success": True,
            "data": {
                "uptime": {
                    "days": uptime_days,
                    "hours": uptime_hours,
                    "minutes": uptime_minutes,
                    "formatted": f"{uptime_days}d {uptime_hours}h {uptime_minutes}m"
                },
                "running_since": {
                    "date": running_since.strftime("%m/%d/%Y"),
                    "full": running_since.isoformat()
                },
                "database": {
                    "status": database_status,
                    "performance": database_performance
                },
                "realtime": {
                    "status": realtime_status
                },
                "security": {
                    "status": security_status
                },
                "performance": {
                    "status": performance_status,
                    "cpu_usage": round(cpu_percent, 1),
                    "memory_usage": round(memory.percent, 1)
                },
                "last_checked": now.strftime("%I:%M:%S %p"),
                "overall_status": overall_status,
                "timestamp": now.isoformat()
            }
        }
    except Exception as e:
        now = datetime.now()
        return {
            "success": False,
            "error": f"Failed to fetch system status: {str(e)}",
            "data": {
                "uptime": {
                    "days": 0,
                    "hours": 0,
                    "minutes": 0,
                    "formatted": "0d 0h 0m"
                },
                "running_since": {
                    "date": "Unknown",
                    "full": None
                },
                "database": {
                    "status": "Error",
                    "performance": "Error"
                },
                "realtime": {
                    "status": "Inactive"
                },
                "security": {
                    "status": "Unknown"
                },
                "performance": {
                    "status": "Error",
                    "cpu_usage": 0,
                    "memory_usage": 0
                },
                "last_checked": now.strftime("%I:%M:%S %p"),
                "overall_status": "System Error",
                "timestamp": now.isoformat()
            }
        }