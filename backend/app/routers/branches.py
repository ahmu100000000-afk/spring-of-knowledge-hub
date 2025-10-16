from typing import List, Any
from fastapi import APIRouter, Depends, HTTPException, status
from bson import ObjectId
from datetime import datetime

from ..db import get_branch_collection, get_db
from ..models.branch import BranchCreate, Branch
from ..utils.dynamic_rbac import get_current_user_permissions, PermissionChecker
from ..models.user import User

router = APIRouter()

@router.post("/", response_model=Branch)
async def create_branch(
    branch_in: BranchCreate,
    branches: Any = Depends(get_branch_collection),
    current_user: dict = Depends(get_current_user_permissions),
    db = Depends(get_db),
):
    import uuid
    from app.utils.security import get_password_hash

    now = datetime.utcnow()
    doc = branch_in.dict()

    # Generate a unique code if none provided to avoid duplicate key errors
    if not doc.get("code"):
        doc["code"] = f"BRANCH_{str(uuid.uuid4())[:8].upper()}"

    doc["created_at"] = now
    doc["updated_at"] = now

    try:
        result = await branches.insert_one(doc)
        branch_id = str(result.inserted_id)

        # Create branch admin user with 'admin' role
        branch_admin_email = f"admin@{doc['code'].lower()}.branch"
        branch_admin_user = {
            "email": branch_admin_email,
            "full_name": f"{doc['name']} Administrator",
            "password_hash": get_password_hash("admin123"),  # Default password
            "role": "admin",
            "branch_id": branch_id,
            "is_active": True,
            "created_at": now,
            "updated_at": now,
        }

        # Insert branch admin user
        admin_result = await db.users.insert_one(branch_admin_user)
        admin_user_id = str(admin_result.inserted_id)

        # Assign admin role to the branch admin user
        await db.user_role_assignments.insert_one({
            "user_id": admin_user_id,
            "role_name": "admin",
            "branch_id": branch_id,
            "assigned_at": now,
            "assigned_by": str(current_user.id),
        })

        print(f"✅ Created branch admin user: {branch_admin_email} with role 'admin' for branch {doc['name']}")

        return Branch(id=branch_id, **doc)
    except Exception as e:
        if "duplicate key error" in str(e) and "code" in str(e):
            # If code collision happens, try with a different code
            doc["code"] = f"BRANCH_{str(uuid.uuid4())[:12].upper()}"
            result = await branches.insert_one(doc)
            branch_id = str(result.inserted_id)

            # Create branch admin user for retry case
            branch_admin_email = f"admin@{doc['code'].lower()}.branch"
            branch_admin_user = {
                "email": branch_admin_email,
                "full_name": f"{doc['name']} Administrator",
                "password_hash": get_password_hash("admin123"),
                "role": "admin",
                "branch_id": branch_id,
                "is_active": True,
                "created_at": now,
                "updated_at": now,
            }

            admin_result = await db.users.insert_one(branch_admin_user)
            admin_user_id = str(admin_result.inserted_id)

            await db.user_role_assignments.insert_one({
                "user_id": admin_user_id,
                "role_name": "admin",
                "branch_id": branch_id,
                "assigned_at": now,
                "assigned_by": str(current_user.id),
            })

            return Branch(id=branch_id, **doc)
        else:
            raise

@router.get("/", response_model=List[Branch])
async def list_branches(
    branches: Any = Depends(get_branch_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    cursor = branches.find()
    items: List[Branch] = []
    async for b in cursor:
        items.append(Branch(
            id=str(b["_id"]),
            name=b["name"],
            address=b.get("address"),
            contact_info=b.get("contact_info"),
            logo_url=b.get("logo_url"),
            is_active=b.get("is_active", True),
            created_at=b.get("created_at"),
            updated_at=b.get("updated_at"),
        ))
    return items

@router.get("/{branch_id}", response_model=Branch)
async def get_branch(
    branch_id: str,
    branches: Any = Depends(get_branch_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    b = await branches.find_one({"_id": ObjectId(branch_id)})
    if not b:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")
    return Branch(
        id=branch_id,
        name=b["name"],
        address=b.get("address"),
        contact_info=b.get("contact_info"),
        logo_url=b.get("logo_url"),
        is_active=b.get("is_active", True),
        created_at=b.get("created_at"),
        updated_at=b.get("updated_at"),
    )

@router.put("/{branch_id}", response_model=Branch)
async def update_branch(
    branch_id: str,
    branch_in: BranchCreate,
    branches: Any = Depends(get_branch_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    now = datetime.utcnow()
    update_data = branch_in.dict()
    update_data["updated_at"] = now
    res = await branches.update_one({"_id": ObjectId(branch_id)}, {"$set": update_data})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")
    b = await branches.find_one({"_id": ObjectId(branch_id)})
    return Branch(
        id=branch_id,
        name=b["name"],
        address=b.get("address"),
        contact_info=b.get("contact_info"),
        logo_url=b.get("logo_url"),
        is_active=b.get("is_active", True),
        created_at=b.get("created_at"),
        updated_at=b.get("updated_at"),
    )

@router.delete("/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_branch(
    branch_id: str,
    branches: Any = Depends(get_branch_collection),
    current_user: dict = Depends(get_current_user_permissions),
):
    result = await branches.delete_one({"_id": ObjectId(branch_id)})
    if result.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found")
