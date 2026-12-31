from datetime import datetime
from decimal import Decimal, ROUND_HALF_UP

from pydantic import BaseModel, ConfigDict, Field, field_validator

from models import TransactionType

MONEY_QUANT = Decimal("0.01")


def normalize_category(value: str) -> str:
    cleaned = value.strip().lower()
    if not cleaned:
        raise ValueError("category must not be empty or whitespace")
    return cleaned


def quantize_money(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


class TransactionCreate(BaseModel):
    type: TransactionType = Field(
        ...,
        description="Тип операции: income (доход) или expense (расход)",
        examples=[TransactionType.EXPENSE],
    )
    amount: Decimal = Field(
        ...,
        gt=0,
        max_digits=12,
        decimal_places=2,
        description="Сумма транзакции (строго больше 0, до 2 знаков после запятой)",
        examples=["450.50"],
    )
    category: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="Категория транзакции (например: food, transport, salary)",
        examples=["food"],
    )
    description: str | None = Field(
        default=None,
        max_length=1000,
        description="Опциональный комментарий к операции",
        examples=["Обед в кафе"],
    )

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        return normalize_category(value)


class TransactionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., examples=[1])
    type: TransactionType = Field(..., examples=[TransactionType.EXPENSE])
    amount: Decimal = Field(..., examples=["450.50"])
    category: str = Field(..., examples=["food"])
    description: str | None = Field(default=None, examples=["Обед в кафе"])
    created_at: datetime

    @field_validator("amount", mode="before")
    @classmethod
    def format_amount(cls, value: Decimal | int | float | str) -> Decimal:
        return quantize_money(value)


class BalanceResponse(BaseModel):
    total_income: Decimal = Field(..., examples=["5000.00"])
    total_expense: Decimal = Field(..., examples=["1250.50"])
    balance: Decimal = Field(..., examples=["3749.50"])
    transactions_count: int = Field(..., examples=[4])
    category: str | None = Field(
        default=None,
        description="Категория, по которой посчитан баланс (null — по всем категориям)",
        examples=[None],
    )
