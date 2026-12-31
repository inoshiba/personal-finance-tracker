# Personal Finance Tracker Backend

Компактный REST API для учёта личных доходов и расходов на **FastAPI** и **SQLAlchemy 2.0** с поддержкой **SQLite** (по умолчанию) и **PostgreSQL** (через `DATABASE_URL`).

## Возможности

- Добавление транзакций двух типов: доход (`income`) и расход (`expense`), хранение сумм в точном типе `Numeric(12, 2)` / `Decimal`.
- Фильтрация транзакций по категориям (`food`, `transport`, `salary` и любым другим) и по типу операции (`GET /transactions?category=food&type=expense`).
- Эндпоинт `GET /balance`, который считает доходы, расходы и текущий баланс **одним SQL-запросом** (`SUM` + `CASE` + `COALESCE`), с опциональной фильтрацией по категории.
- Автоматическая интерактивная документация **Swagger UI** (`/docs`) и **ReDoc** (`/redoc`).
- Работает «из коробки» на SQLite и переключается на PostgreSQL одной строкой в `.env`.

## Структура проекта

```text
personal-finance-tracker/
├── main.py                  # Приложение FastAPI, CRUD и SQL-баланс (/balance)
├── models.py                # ORM-модель Transaction и enum TransactionType
├── schemas.py               # Pydantic-схемы валидации и ответов
├── database.py              # Подключение SQLAlchemy (SQLite / PostgreSQL)
├── tests/
│   └── test_transactions.py # Автотесты API (pytest + TestClient)
├── requirements.txt
└── .env.example
```

## Быстрый старт

### 1. Виртуальное окружение и зависимости

**Windows (PowerShell):**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Запуск сервера

```bash
uvicorn main:app --reload
```

После запуска сервис доступен по адресам:

- API: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`

По умолчанию автоматически создаётся локальная база `finance.db` (SQLite) — устанавливать PostgreSQL не обязательно.

## Переключение на PostgreSQL

Скопируйте `.env.example` в `.env` и укажите строку подключения:

```env
DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/finance_tracker
```

Обычный формат `postgresql://...` также поддерживается — драйвер `psycopg` подставится автоматически.

## Эндпоинты API

| Метод | Путь | Описание | Статус |
|---|---|---|---|
| `GET` | `/health` | Проверка работы сервиса | `200` |
| `POST` | `/transactions` | Добавить доход или расход | `201` |
| `GET` | `/transactions` | Список транзакций (`?category=...&type=income\|expense`) | `200` |
| `GET` | `/transactions/{transaction_id}` | Получить транзакцию по ID | `200` / `404` |
| `DELETE` | `/transactions/{transaction_id}` | Удалить транзакцию | `204` / `404` |
| `GET` | `/balance` | Текущий баланс через SQL (опционально `?category=...`) | `200` |

### Примеры запросов (`curl`)

```bash
# Добавить доход (зарплата)
curl -X POST http://127.0.0.1:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{"type": "income", "amount": "5000.00", "category": "salary", "description": "Зарплата"}'

# Добавить расход (еда)
curl -X POST http://127.0.0.1:8000/transactions \
  -H "Content-Type: application/json" \
  -d '{"type": "expense", "amount": "450.50", "category": "food", "description": "Продукты"}'

# Фильтрация по категории
curl "http://127.0.0.1:8000/transactions?category=food"

# Получить текущий баланс (считается в SQL)
curl http://127.0.0.1:8000/balance
```

## Запуск тестов

```bash
pytest -v
```

## Документация Swagger (`/docs`)

Откройте `http://127.0.0.1:8000/docs` после запуска сервера, чтобы интерактивно протестировать API и добавить скриншот в портфолио:

<!-- Сохраните скриншот как docs/swagger.png и раскомментируйте строку ниже -->
<!-- ![Swagger UI](docs/swagger.png) -->
