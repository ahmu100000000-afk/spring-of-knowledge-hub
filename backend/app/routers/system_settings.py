from fastapi import APIRouter, Depends, HTTPException, status
from typing import Dict, Any
from motor.motor_asyncio import AsyncIOMotorCollection

from ..db import get_system_settings_collection
from ..models.system_settings import SystemSettings, SystemSettingsUpdate
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..utils.rbac import has_permission, Permission

router = APIRouter()


@router.get("/", response_model=Dict[str, Any])
async def get_system_settings(
    system_settings_collection: AsyncIOMotorCollection = Depends(get_system_settings_collection),
    current_user: dict = Depends(get_current_user_permissions)
):
    """Get current system settings including currency and language"""
    settings = await system_settings_collection.find_one()

    if not settings:
        # Return default settings if none exist
        return {
            "school_name": "Spring of Knowledge Academy",
            "currency": "ETB",
            "language": "en"
        }

    return {
        "id": str(settings["_id"]),
        "school_name": settings.get("school_name", "Spring of Knowledge Academy"),
        "currency": settings.get("currency", "ETB"),
        "language": settings.get("language", "en")
    }


@router.put("/", response_model=Dict[str, Any])
async def update_system_settings(
    settings_update: SystemSettingsUpdate,
    system_settings_collection: AsyncIOMotorCollection = Depends(get_system_settings_collection),
    current_user: dict = Depends(get_current_user_permissions)
):
    """Update system settings (currency and language only)"""

    # Check permissions
    if not has_permission(current_user.get("role"), Permission.SYSTEM_SETTINGS):
        raise HTTPException(status_code=403, detail="Permission denied")

    # Prepare update data
    update_data = {}
    if settings_update.currency is not None:
        update_data["currency"] = settings_update.currency
    if settings_update.language is not None:
        update_data["language"] = settings_update.language

    if not update_data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No valid fields to update"
        )

    # Update the first (and should be only) system settings document
    result = await system_settings_collection.update_one(
        {},  # Match the first document
        {"$set": update_data}
    )

    if result.modified_count == 0:
        # If no document exists, create one
        await system_settings_collection.insert_one({
            "school_name": "Spring of Knowledge Academy",
            **update_data
        })

    # Return updated settings
    settings = await system_settings_collection.find_one()

    return {
        "id": str(settings["_id"]),
        "school_name": settings.get("school_name", "Spring of Knowledge Academy"),
        "currency": settings.get("currency", "ETB"),
        "language": settings.get("language", "en"),
        "message": "Settings updated successfully"
    }
