from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, EmailStr, Field


class Contact(BaseModel):
    id: Optional[int] = None
    name: str = Field(..., min_length=1, max_length=80)
    phone: str = Field(..., min_length=3, max_length=30)
    email: EmailStr


class Note(BaseModel):
    id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=100)
    content: str = Field(..., min_length=1)


class Message(BaseModel):
    id: Optional[int] = None
    sender: str = Field(..., min_length=1, max_length=30)
    text: str = Field(..., min_length=1, max_length=1200)


class Event(BaseModel):
    id: Optional[int] = None
    title: str = Field(..., min_length=1, max_length=100)
    date: str = Field(..., min_length=4, max_length=20)
