from pydantic import BaseModel, ConfigDict, EmailStr, Field


class ProfileFields(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: str | None = Field(None, max_length=120)
    address: str | None = Field(None, max_length=400)
    city: str | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    budget: float | None = None
    lat: float | None = None
    lng: float | None = None


class SignupIn(ProfileFields):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class EvalTokenIn(BaseModel):
    model_config = ConfigDict(extra="ignore")
    diet: str | None = "nonveg"
    allergens: list[str] | None = None
    city: str | None = "Bengaluru"
    budget: float | None = 500
    address: str | None = None
