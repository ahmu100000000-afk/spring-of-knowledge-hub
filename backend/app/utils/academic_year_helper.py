"""
Academic Year Helper Utilities

Centralized utilities for managing academic year across the system.
This ensures consistency in academic year handling throughout the application.
"""

from typing import Optional
from datetime import datetime
from motor.motor_asyncio import AsyncIOMotorCollection


async def get_current_academic_year(
    academic_years_collection: AsyncIOMotorCollection,
    branch_id: Optional[str] = None
) -> str:
    """
    Get the current academic year from the database.

    Falls back to calculated academic year if no current year is set in DB.

    Args:
        academic_years_collection: The academic_years collection
        branch_id: Optional branch ID for branch-specific academic year

    Returns:
        str: Academic year in format "YYYY-YYYY" (e.g., "2024-2025")
    """
    # Try to get current academic year from database
    query = {"is_current": True}
    if branch_id:
        query["branch_id"] = branch_id

    academic_year_doc = await academic_years_collection.find_one(query)

    if academic_year_doc and "year" in academic_year_doc:
        return academic_year_doc["year"]

    # Fallback: Calculate based on current date
    # Academic year typically starts in September
    return calculate_academic_year()


def calculate_academic_year(reference_date: Optional[datetime] = None) -> str:
    """
    Calculate academic year based on a reference date.

    Academic year runs from September to August.
    - Sep-Dec: Current year to next year (e.g., Sept 2024 = "2024-2025")
    - Jan-Aug: Previous year to current year (e.g., Jan 2025 = "2024-2025")

    Args:
        reference_date: Optional date to calculate from (defaults to now)

    Returns:
        str: Academic year in format "YYYY-YYYY"
    """
    if reference_date is None:
        reference_date = datetime.utcnow()

    # Academic year starts in September (month 9)
    if reference_date.month >= 9:
        # September onwards: current year to next year
        start_year = reference_date.year
        end_year = reference_date.year + 1
    else:
        # January to August: previous year to current year
        start_year = reference_date.year - 1
        end_year = reference_date.year

    return f"{start_year}-{end_year}"


def get_academic_year_from_user(
    current_user: dict,
    default: Optional[str] = None
) -> str:
    """
    Get academic year from user context, with fallback.

    Args:
        current_user: Current user dict from authentication
        default: Default academic year if not in user context

    Returns:
        str: Academic year in format "YYYY-YYYY"
    """
    # Check if user has academic year in their context
    if "academic_year" in current_user and current_user["academic_year"]:
        return current_user["academic_year"]

    # Use provided default
    if default:
        return default

    # Final fallback: calculate based on current date
    return calculate_academic_year()
