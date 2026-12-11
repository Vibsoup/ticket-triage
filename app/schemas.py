"""The triage schema: the single source of truth for what the AI must return.

WHY Enums (Literal types): the model can only answer with one of these exact
values. Anything else ("billing issue", "P5", "angry") fails Pydantic
validation and triggers a retry. This stops free-text labels that would
break the filters and the dashboard.
"""
from typing import Literal

from pydantic import BaseModel, Field

Category = Literal[
    "Billing", "Refund", "Order & Delivery", "Account", "Bug report", "Fraud & Security", "Feedback", "Other"
]
Priority = Literal["P1", "P2", "P3", "P4"]
Sentiment = Literal["Positive", "Neutral", "Negative", "Frustrated"]
Team = Literal["Payments", "Logistics", "Account Support", "Engineering", "Trust & Safety", "Customer Success"]

CATEGORIES: tuple[str, ...] = Category.__args__
PRIORITIES: tuple[str, ...] = Priority.__args__
SENTIMENTS: tuple[str, ...] = Sentiment.__args__
TEAMS: tuple[str, ...] = Team.__args__

# Default routing: which team owns each category. Used in the prompt and by the fallback.
CATEGORY_TO_TEAM: dict[str, str] = {
    "Billing": "Payments",
    "Refund": "Payments",
    "Order & Delivery": "Logistics",
    "Account": "Account Support",
    "Bug report": "Engineering",
    "Fraud & Security": "Trust & Safety",
    "Feedback": "Customer Success",
    "Other": "Customer Success",
}

PRIORITY_GUIDE = {
    "P1": "Critical: money lost or stolen, account hacked, safety/food-safety risk, service down for many users",
    "P2": "High: customer blocked or charged wrongly, urgent wording, order missing/late today",
    "P3": "Normal: issue with a workaround, general how-to, non-urgent change",
    "P4": "Low: feedback, praise, suggestions, questions with no impact",
}

MAX_TICKET_CHARS = 2000


class TriageResult(BaseModel):
    """What the LLM must return. extra='forbid' rejects unexpected keys."""

    model_config = {"extra": "forbid"}

    category: Category
    priority: Priority
    sentiment: Sentiment
    team: Team
    reply: str = Field(min_length=10, max_length=1200)
    summary: str = Field(min_length=3, max_length=200)


class TicketIn(BaseModel):
    subject: str | None = Field(default=None, max_length=200)
    body: str = Field(min_length=3, max_length=MAX_TICKET_CHARS)
    external_id: str | None = Field(default=None, max_length=50)
