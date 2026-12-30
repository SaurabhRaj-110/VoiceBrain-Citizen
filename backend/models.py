from typing import Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field

Language = Literal["en", "hi", "hi-en"]
Value = Literal["yes", "no", "unsure"]
Stage = Literal[
    "intake",
    "intent",
    "pathway",
    "information",
    "validation",
    "documents",
    "review",
    "next",
]


class Model(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Start(Model):
    consent: bool = False
    language: Language = "en"


class Revision(Model):
    revision: int = Field(ge=0)


class Turn(Revision):
    text: str = Field(min_length=1, max_length=500)
    confidence: float | None = Field(None, ge=0, le=1)


class Change(Revision):
    field: str = Field(max_length=64)
    value: Value


class Event(Model):
    step: Stage
    input: str
    reply: str
    references: list[str]
    decision: str
    changes: dict[str, Value]
    engine: str


class Case(Start):
    id: UUID = Field(default_factory=uuid4)
    revision: int = 0
    intent: str = ""
    values: dict[str, Value] = {}
    pending: dict[str, Value] = {}
    history: list[Event] = []
    final: bool = False
    summary_order: list[str] = []


class Finding(Model):
    key: str
    value: Value
    span: str


class Plan(Model):
    intent: Literal[
        "journey", "answer", "question", "unsupported", "authority", "unclear"
    ]
    evidence: str
    findings: list[Finding]
    topic: str
    style: Literal["plain", "explain"]
    confidence: float = Field(default=0.8, ge=0, le=1)


class Transcript(Model):
    text: str = Field(max_length=500)
    unclear: bool


class Outline(Model):
    ordered_keys: list[str]


class Preferences(Revision):
    language: Language
    consent: bool


class Login(Model):
    model_config = ConfigDict(str_strip_whitespace=False)
    username: str = Field(pattern=r"^[a-zA-Z0-9_-]{3,40}$")
    password: str = Field(min_length=15, max_length=128, repr=False)


class PasswordChange(Model):
    model_config = ConfigDict(str_strip_whitespace=False)
    current: str = Field(min_length=15, max_length=128, repr=False)
    replacement: str = Field(min_length=15, max_length=128, repr=False)
