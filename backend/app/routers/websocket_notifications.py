"""
WebSocket Notifications Router - Real-time notification endpoints
"""
from fastapi import APIRouter, Depends, HTTPException, status
from typing import Any, List, Dict
from bson import ObjectId

from ..db import get_db
from ..utils.dynamic_rbac import get_current_user, get_current_user_permissions
from ..services.notification_service import NotificationService
from ..services.realtime_notification_broadcaster import get_notification_broadcaster
from ..models.notifications import NotificationType, NotificationPriority, RecipientType, NotificationChannel

router = APIRouter()


@router.get("/notifications/me")
async def get_my_notifications(
    unread_only: bool = False,
    limit: int = 50,
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """Get notifications for current user"""
    notification_service = NotificationService(db)

    notifications = await notification_service.get_user_notifications(
        user_id=current_user.get("user_id"),
        unread_only=unread_only,
        limit=limit
    )

    return {
        "notifications": notifications,
        "count": len(notifications)
    }


@router.get("/notifications/me/unread-count")
async def get_unread_count(
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """Get unread notification count for current user"""
    notification_service = NotificationService(db)

    count = await notification_service.get_unread_count(
        user_id=current_user.get("user_id")
    )

    return {"unread_count": count}


@router.post("/notifications/{notification_id}/read")
async def mark_notification_read(
    notification_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """Mark notification as read"""
    notification_service = NotificationService(db)

    success = await notification_service.mark_as_read(
        notification_id=notification_id,
        user_id=current_user.get("user_id")
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    return {"message": "Notification marked as read"}


@router.delete("/notifications/{notification_id}")
async def delete_notification(
    notification_id: str,
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """Delete notification for current user"""
    notification_service = NotificationService(db)

    success = await notification_service.delete_notification(
        notification_id=notification_id,
        user_id=current_user.get("user_id")
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Notification not found"
        )

    return {"message": "Notification deleted"}


@router.post("/notifications/send")
async def send_notification(
    notification_data: Dict[str, Any],
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """Create and send a notification (admin/teacher only)"""
    # Check permissions
    user_role = current_user.get("role", "")
    if user_role not in ["admin", "superadmin", "hq_admin", "teacher"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions"
        )

    notification_service = NotificationService(db)
    broadcaster = get_notification_broadcaster(db)

    # Create notification
    notification_id = await notification_service.create_notification(
        title=notification_data.get("title"),
        message=notification_data.get("message"),
        notification_type=NotificationType(notification_data.get("type", "announcement")),
        sender_id=current_user.get("user_id"),
        sender_name=current_user.get("full_name", "User"),
        sender_role=current_user.get("role"),
        recipient_type=RecipientType(notification_data.get("recipient_type", "all_users")),
        target_users=notification_data.get("target_users", []),
        target_roles=notification_data.get("target_roles", []),
        target_branches=notification_data.get("target_branches", []),
        target_classes=notification_data.get("target_classes", []),
        priority=NotificationPriority(notification_data.get("priority", "medium")),
        channels=[NotificationChannel(ch) for ch in notification_data.get("channels", ["in_app"])],
        action_url=notification_data.get("action_url"),
        action_text=notification_data.get("action_text"),
        branch_id=current_user.get("branch_id"),
        metadata=notification_data.get("metadata", {})
    )

    # Send notification
    result = await notification_service.send_notification(notification_id)

    return {
        "message": "Notification sent",
        "notification_id": notification_id,
        "recipients_count": result.get("recipients_count", 0)
    }


@router.post("/notifications/broadcast-system")
async def broadcast_system_notification(
    notification_data: Dict[str, Any],
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db)
):
    """Broadcast system-wide notification (admin only)"""
    # Check permissions
    user_role = current_user.get("role", "")
    if user_role not in ["admin", "superadmin", "hq_admin"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin privileges required"
        )

    broadcaster = get_notification_broadcaster(db)

    await broadcaster.broadcast_system_notification(
        title=notification_data.get("title"),
        message=notification_data.get("message"),
        notification_type=notification_data.get("type", "system"),
        priority=notification_data.get("priority", "medium"),
        branch_id=notification_data.get("branch_id"),
        action_url=notification_data.get("action_url"),
        metadata=notification_data.get("metadata", {})
    )

    return {"message": "System notification broadcasted"}
