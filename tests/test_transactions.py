from collections.abc import Generator
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from database import Base, _normalize_database_url, get_db  # noqa: E402
from main import app  # noqa: E402


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    test_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.clear()
        Base.metadata.drop_all(bind=test_engine)
        test_engine.dispose()


def test_health_check(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_empty_balance(client: TestClient) -> None:
    response = client.get("/balance")
    assert response.status_code == 200
    assert response.json() == {
        "total_income": "0.00",
        "total_expense": "0.00",
        "balance": "0.00",
        "transactions_count": 0,
        "category": None,
    }


def test_create_transaction_and_normalize_category(client: TestClient) -> None:
    response = client.post(
        "/transactions",
        json={
            "type": "expense",
            "amount": "320.50",
            "category": "  Food ",
            "description": "Кофе и сэндвич",
        },
    )
    assert response.status_code == 201
    data = response.json()
    assert data["id"] == 1
    assert data["type"] == "expense"
    assert data["amount"] == "320.50"
    assert data["category"] == "food"
    assert data["description"] == "Кофе и сэндвич"
    assert "created_at" in data


def test_create_transaction_validation_errors(client: TestClient) -> None:
    zero_amount = client.post(
        "/transactions",
        json={"type": "income", "amount": 0, "category": "salary"},
    )
    assert zero_amount.status_code == 422

    negative_amount = client.post(
        "/transactions",
        json={"type": "expense", "amount": "-10.00", "category": "food"},
    )
    assert negative_amount.status_code == 422

    blank_category = client.post(
        "/transactions",
        json={"type": "expense", "amount": "15.00", "category": "   "},
    )
    assert blank_category.status_code == 422

    bad_type = client.post(
        "/transactions",
        json={"type": "transfer", "amount": "100.00", "category": "bank"},
    )
    assert bad_type.status_code == 422


def test_list_transactions_and_filters(client: TestClient) -> None:
    client.post(
        "/transactions",
        json={"type": "income", "amount": "5000.00", "category": "salary"},
    )
    client.post(
        "/transactions",
        json={"type": "expense", "amount": "450.25", "category": "food"},
    )
    client.post(
        "/transactions",
        json={"type": "expense", "amount": "120.00", "category": "transport"},
    )

    all_items = client.get("/transactions")
    assert all_items.status_code == 200
    assert len(all_items.json()) == 3

    by_category = client.get("/transactions", params={"category": " FOOD "})
    assert by_category.status_code == 200
    assert len(by_category.json()) == 1
    assert by_category.json()[0]["category"] == "food"

    by_type = client.get("/transactions", params={"type": "expense"})
    assert by_type.status_code == 200
    assert len(by_type.json()) == 2


def test_balance_sql_aggregation_and_category_filter(client: TestClient) -> None:
    client.post(
        "/transactions",
        json={"type": "income", "amount": "5000.00", "category": "salary"},
    )
    client.post(
        "/transactions",
        json={"type": "income", "amount": "250.75", "category": "freelance"},
    )
    client.post(
        "/transactions",
        json={"type": "expense", "amount": "450.25", "category": "food"},
    )
    client.post(
        "/transactions",
        json={"type": "expense", "amount": "120.50", "category": "transport"},
    )

    overall = client.get("/balance")
    assert overall.status_code == 200
    assert overall.json() == {
        "total_income": "5250.75",
        "total_expense": "570.75",
        "balance": "4680.00",
        "transactions_count": 4,
        "category": None,
    }

    food_only = client.get("/balance", params={"category": "Food"})
    assert food_only.status_code == 200
    assert food_only.json() == {
        "total_income": "0.00",
        "total_expense": "450.25",
        "balance": "-450.25",
        "transactions_count": 1,
        "category": "food",
    }


def test_get_and_delete_transaction(client: TestClient) -> None:
    created = client.post(
        "/transactions",
        json={"type": "expense", "amount": "99.99", "category": "transport"},
    ).json()
    tid = created["id"]

    fetched = client.get(f"/transactions/{tid}")
    assert fetched.status_code == 200
    assert fetched.json()["amount"] == "99.99"

    deleted = client.delete(f"/transactions/{tid}")
    assert deleted.status_code == 204

    assert client.get(f"/transactions/{tid}").status_code == 404
    assert client.delete(f"/transactions/{tid}").status_code == 404

    balance_after = client.get("/balance").json()
    assert balance_after["balance"] == "0.00"
    assert balance_after["transactions_count"] == 0


def test_database_url_normalization() -> None:
    assert _normalize_database_url("sqlite:///./finance.db") == "sqlite:///./finance.db"
    assert (
        _normalize_database_url("postgresql://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )
    assert (
        _normalize_database_url("postgres://user:pass@localhost:5432/db")
        == "postgresql+psycopg://user:pass@localhost:5432/db"
    )


def test_swagger_docs_and_openapi_schema(client: TestClient) -> None:
    docs = client.get("/docs")
    assert docs.status_code == 200
    assert "Swagger UI" in docs.text

    openapi = client.get("/openapi.json")
    assert openapi.status_code == 200
    paths = openapi.json()["paths"]
    assert "/transactions" in paths
    assert "/transactions/{transaction_id}" in paths
    assert "/balance" in paths
