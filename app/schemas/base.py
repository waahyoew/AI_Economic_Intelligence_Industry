from typing import Generic, TypeVar, Optional, List, Any
from pydantic import BaseModel

T = TypeVar('T')

class ResponseModel(BaseModel, Generic[T]):
    status: str = "success"
    message: str = ""
    data: Optional[T] = None
    total: Optional[int] = None

class ErrorResponse(BaseModel):
    status: str = "error"
    message: str
    detail: Optional[Any] = None
