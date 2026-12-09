from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

ROLES = {
    "triage": ("intake", {"report", "schedule"}),
    "monitoring": ("monitor", {"observation", "condition"}),
    "coordination": ("follow-up", {"schedule", "condition"}),
    "reviewer": (
        "review",
        {"report", "schedule", "observation", "condition", "sensitive"},
    ),
}
WRITE = {
    "triage": {"report"},
    "monitoring": {"observation", "condition"},
    "coordination": set(),
    "reviewer": {"instruction", "report", "condition", "observation"},
}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Qualifier(Strict):
    evidence: str = Field(pattern=r"^[a-z0-9-]{1,72}$")
    relation: Literal["requires", "temporary-exception"]
    until_day: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def check_window(self):
        if (self.relation == "temporary-exception") != (self.until_day is not None):
            raise ValueError(
                "Exactly a temporary exception requires an inclusive end day"
            )
        return self


class Event(Strict):
    id: str = Field(pattern=r"^[a-z0-9-]{1,72}$")
    kind: Literal["instruction", "condition", "report", "observation"]
    category: Literal["schedule", "condition", "report", "observation", "sensitive"]
    body: str = Field(min_length=1, max_length=4000)
    effective: int = Field(ge=0)
    target: str = ""  # previous instruction version, or instruction quoted in a report
    guard: str = ""  # evidence governing this instruction
    qualifiers: list[Qualifier] = Field(default_factory=list, max_length=16)
    due: int | None = Field(default=None, ge=0)
    blocking: bool = False
    expires: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_shape(self):
        allowed = {
            "instruction": {"schedule"},
            "condition": {"condition", "sensitive"},
            "report": {"report"},
            "observation": {"observation", "sensitive"},
        }
        if self.category not in allowed[self.kind]:
            raise ValueError("Category incompatible with event type")
        if self.kind != "instruction" and (
            self.guard or self.qualifiers or self.due is not None
        ):
            raise ValueError("Only instructions govern a follow-up")
        if self.target and self.kind not in {"instruction", "report"}:
            raise ValueError("Target must identify an instruction")
        if self.blocking and self.kind != "condition":
            raise ValueError("Only a condition can block execution")
        refs = [q.evidence for q in self.qualifiers]
        if len(refs) != len(set(refs)) or self.guard in refs:
            raise ValueError("Each governing reference must be distinct")
        if any(
            q.relation == "temporary-exception"
            and (not self.guard or q.until_day < self.effective)
            for q in self.qualifiers
        ):
            raise ValueError(
                "A temporary exception needs a governing condition and a valid end day"
            )
        return self


class Query(Strict):
    mode: Literal["topic", "current"] = "topic"
    text: str = Field(default="check-in schedule", min_length=1, max_length=200)
    effective: int | None = Field(default=None, ge=0)
    known: int | None = Field(default=None, ge=0)
    budget: int = Field(default=256, ge=1, le=32768)


class Clock(Strict):
    day: int = Field(ge=0, le=36500)


class Grant(Strict):
    enabled: bool
