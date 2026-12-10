"""What the extraction agent must return for each founder update."""

from typing import Literal

from pydantic import BaseModel, Field

AskCategory = Literal["fundraising", "hiring", "sales_intros", "go_to_market", "product", "regulatory", "finance", "other"]
MetricName = Literal["revenue_inr", "burn_inr", "cash_inr", "headcount", "customers"]


class MetricValue(BaseModel):
    name: MetricName
    value: float = Field(description="Plain number. Convert lakh (1e5) and crore (1e7) to INR.")
    quote: str = Field(description="Exact words from the update that state this number")


class FounderAsk(BaseModel):
    category: AskCategory
    text: str = Field(description="What the founder is asking for, in one sentence")
    quote: str = Field(description="Exact words from the update")


class UpdateReading(BaseModel):
    company_name: str
    month: str = Field(description="YYYY-MM of the month the numbers describe (usually the month before the email)")
    metrics: list[MetricValue] = Field(default_factory=list, description="Only numbers the update states; never estimate")
    highlights: list[str] = Field(default_factory=list, description="Up to three short wins or problems")
    asks: list[FounderAsk] = Field(default_factory=list)
