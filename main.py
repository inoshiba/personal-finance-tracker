from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Query, Response, status
from sqlalchemy import Numeric, case, func, select
from sqlalchemy.orm import Session

from database import Base, engine, get_db
from models import Transaction, TransactionType
from schemas import (
    BalanceResponse,
    TransactionCreate,
    TransactionResponse,
    quantize_money,
)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="Personal Finance Tracker API",
    description=(
        "REST API для учёта личных доходов и расходов на FastAPI и SQLAlchemy: "
        "транзакции, фильтрация по категориям и расчёт баланса через SQL."
    ),
    version="1.0.0",
    lifespan=lifespan,
)


def _normalize_filter_category(category: str | None) -> str | None:
    if category is None:
        return None
    cleaned = category.strip().lower()
    return cleaned or None


@app.get(
    "/health",
    tags=["System"],
    summary="Проверка состояния сервиса",
)
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post(
    "/transactions",
    response_model=TransactionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Transactions"],
    summary="Добавить транзакцию (доход или расход)",
)
def create_transaction(
    payload: TransactionCreate,
    db: Session = Depends(get_db),
) -> Transaction:
    transaction = Transaction(
        type=payload.type,
        amount=payload.amount,
        category=payload.category,
        description=payload.description,
    )
    db.add(transaction)
    db.commit()
    db.refresh(transaction)
    return transaction


@app.get(
    "/transactions",
    response_model=list[TransactionResponse],
    tags=["Transactions"],
    summary="Получить список транзакций",
)
def list_transactions(
    category: str | None = Query(
        default=None,
        description="Фильтр по категории (например: food, transport, salary)",
    ),
    transaction_type: TransactionType | None = Query(
        default=None,
        alias="type",
        description="Фильтр по типу операции: income или expense",
    ),
    db: Session = Depends(get_db),
) -> list[Transaction]:
    stmt = select(Transaction).order_by(
        Transaction.created_at.desc(),
        Transaction.id.desc(),
    )
    normalized_category = _normalize_filter_category(category)
    if normalized_category is not None:
        stmt = stmt.where(Transaction.category == normalized_category)
    if transaction_type is not None:
        stmt = stmt.where(Transaction.type == transaction_type)
    return list(db.scalars(stmt).all())


@app.get(
    "/transactions/{transaction_id}",
    response_model=TransactionResponse,
    tags=["Transactions"],
    summary="Получить транзакцию по ID",
)
def get_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
) -> Transaction:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction with id={transaction_id} not found",
        )
    return transaction


@app.delete(
    "/transactions/{transaction_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    tags=["Transactions"],
    summary="Удалить транзакцию",
)
def delete_transaction(
    transaction_id: int,
    db: Session = Depends(get_db),
) -> Response:
    transaction = db.get(Transaction, transaction_id)
    if transaction is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction with id={transaction_id} not found",
        )
    db.delete(transaction)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get(
    "/balance",
    response_model=BalanceResponse,
    tags=["Analytics"],
    summary="Посчитать текущий баланс через SQL",
)
def get_balance(
    category: str | None = Query(
        default=None,
        description="Опционально: посчитать баланс только по указанной категории",
    ),
    db: Session = Depends(get_db),
) -> BalanceResponse:
    total_income_expr = func.coalesce(
        func.sum(
            case(
                (Transaction.type == TransactionType.INCOME, Transaction.amount),
                else_=0,
            )
        ),
        0,
        type_=Numeric(12, 2),
    ).label("total_income")

    total_expense_expr = func.coalesce(
        func.sum(
            case(
                (Transaction.type == TransactionType.EXPENSE, Transaction.amount),
                else_=0,
            )
        ),
        0,
        type_=Numeric(12, 2),
    ).label("total_expense")

    balance_expr = func.coalesce(
        func.sum(
            case(
                (Transaction.type == TransactionType.INCOME, Transaction.amount),
                (Transaction.type == TransactionType.EXPENSE, -Transaction.amount),
                else_=0,
            )
        ),
        0,
        type_=Numeric(12, 2),
    ).label("balance")

    count_expr = func.count(Transaction.id).label("transactions_count")

    stmt = select(
        total_income_expr,
        total_expense_expr,
        balance_expr,
        count_expr,
    )

    normalized_category = _normalize_filter_category(category)
    if normalized_category is not None:
        stmt = stmt.where(Transaction.category == normalized_category)

    row = db.execute(stmt).one()
    return BalanceResponse(
        total_income=quantize_money(row.total_income),
        total_expense=quantize_money(row.total_expense),
        balance=quantize_money(row.balance),
        transactions_count=int(row.transactions_count),
        category=normalized_category,
    )
