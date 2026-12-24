from pydantic import BaseModel, Field


class CartAddIn(BaseModel):
    dish_id: str = Field(min_length=1, max_length=20)
    quantity: int = 1
    mode: str = "add"
    replace_cart: bool = False


class PlaceOrderIn(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=64)
    acknowledge: bool = False


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    hinglish: bool = False
