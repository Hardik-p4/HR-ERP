from pydantic import BaseModel, Field
from typing import Optional

class QueryParams(BaseModel):
    """Pydantic model validating standard pagination, sorting, and search query parameters."""
    page: int = Field(default=1, ge=1, description="Page number (1-indexed)")
    limit: int = Field(default=20, ge=1, le=100, description="Number of items per page (Max 100)")
    sort_by: Optional[str] = Field(default=None, description="Field name to sort results by")
    sort_order: str = Field(default="asc", pattern="^(asc|desc)$", description="Sort order direction: 'asc' or 'desc'")
    search: Optional[str] = Field(default=None, description="Text-based search string")
