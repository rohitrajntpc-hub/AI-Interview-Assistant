from typing import Annotated, Literal
from pydantic import BaseModel, EmailStr, Field, StringConstraints, field_validator

DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Language = Literal["en-US", "en-GB", "en-IN", "hi-IN", "es-ES", "fr-FR", "de-DE"]


class Login(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)

    @field_validator("password")
    @classmethod
    def bcrypt_length(cls, value: str) -> str:
        if len(value.encode()) > 72:
            raise ValueError("Password must fit in 72 UTF-8 bytes")
        return value


class Register(Login):
    name: DisplayName


class ProfilePatch(BaseModel):
    name: DisplayName | None = None
    voice: str | None = Field(default=None, max_length=150)
    language: Language | None = None
    theme: Literal["light", "dark", "system"] | None = None


class Profile(BaseModel):
    id: str
    email: EmailStr
    name: str
    voice: str
    language: Language
    theme: Literal["light", "dark", "system"]


class AuthResult(BaseModel):
    access_token: str
    user: Profile


class DeleteAccount(BaseModel):
    password: str = Field(min_length=8, max_length=72)

    _bcrypt_length = field_validator("password")(Login.bcrypt_length.__func__)
