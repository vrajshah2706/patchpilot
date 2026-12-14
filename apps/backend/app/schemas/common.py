from pydantic import BaseModel, ConfigDict


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)

# Generic type - any type can be passed 
class Page[T](BaseModel):
    items: list[T] 
    total: int
    limit: int
    offset: int 
    