from datetime import date
from typing import Literal

from pydantic import BaseModel, Field


class ExtractedTransaction(BaseModel):
    amount: float | int | None = None
    type: Literal["income", "expense"] | None = None
    description: str | None = None
    category_id: int | None = None
    wallet_id: int | None = None
    transaction_date: date | None = None

    def is_complete(self) -> bool:
        return all(
            [
                self.amount is not None and self.amount > 0,
                self.type is not None,
                self.description is not None and len(self.description.strip()) > 0,
                self.category_id is not None,
                self.wallet_id is not None,
                self.transaction_date is not None,
            ]
        )


class UserContext(BaseModel):
    user_id: int
    categories: list[dict] = Field(default_factory=list)
    wallets: list[dict] = Field(default_factory=list)


class PendingTransaction(BaseModel):
    tx_id: str
    chat_id: int
    transaction: ExtractedTransaction


class TransactionCreatePayload(BaseModel):
    telegram_id: int
    amount: float | int
    type: Literal["income", "expense"]
    description: str
    category_id: int
    wallet_id: int
    transaction_date: date


class ChatExtractRequest(BaseModel):
    text: str
    user_id: int
    project_id: int
    draft: "ChatExtractedTransaction | None" = None
    outcome_categories: list[dict] = Field(default_factory=list)
    outcome_types: list[dict] = Field(default_factory=list)
    income_types: list[dict] = Field(default_factory=list)
    payments: list[dict] = Field(default_factory=list)
    detail_tags: list[dict] = Field(default_factory=list)
    parent_outcomes: list[dict] = Field(default_factory=list)


class ChatExtractedTransaction(BaseModel):
    kind: Literal["outcome_flat", "outcome_parent", "outcome_detail", "income"] | None = None
    title: str | None = None
    amount: float | int | None = None
    transaction_date: date | None = None
    master_outcome_category_id: int | None = None
    master_outcome_type_id: int | None = None
    master_income_type_id: int | None = None
    master_payment_id: int | None = None
    outcome_id: int | None = None
    tag_ids: list[int] = Field(default_factory=list)
    note: str | None = None

    def missing_fields(self) -> list[str]:
        if self.kind is None:
            return ["kind"]

        missing: list[str] = []
        if not self.title or not self.title.strip():
            missing.append("title")
        if self.transaction_date is None:
            missing.append("transaction_date")

        if self.kind == "outcome_flat":
            if self.amount is None or self.amount <= 0:
                missing.append("amount")
            if self.master_outcome_category_id is None:
                missing.append("master_outcome_category_id")
            if self.master_payment_id is None:
                missing.append("master_payment_id")
        elif self.kind == "outcome_parent":
            if self.master_outcome_category_id is None:
                missing.append("master_outcome_category_id")
        elif self.kind == "outcome_detail":
            if self.outcome_id is None:
                missing.append("outcome_id")
            if self.amount is None or self.amount <= 0:
                missing.append("amount")
            if self.master_payment_id is None:
                missing.append("master_payment_id")
        elif self.kind == "income":
            if self.amount is None or self.amount <= 0:
                missing.append("amount")
            if self.master_income_type_id is None:
                missing.append("master_income_type_id")
            if self.master_payment_id is None:
                missing.append("master_payment_id")

        return missing

    def is_complete(self) -> bool:
        return len(self.missing_fields()) == 0


class ChatExtractResponse(BaseModel):
    transaction: ChatExtractedTransaction
    is_complete: bool
    missing_fields: list[str] = Field(default_factory=list)
