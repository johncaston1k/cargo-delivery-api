import os
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from importlib.resources import files
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    MetaData,
    String,
    Table,
    Uuid,
    create_engine,
    select,
)

from . import calculations as calc
from . import models as m

url = os.getenv("DATABASE_URL", "sqlite:///cargo.db")
if url.startswith(("postgres://", "postgresql://")):
    url = "postgresql+psycopg://" + url.split("://", 1)[1]
engine = create_engine(url, pool_pre_ping=True)
metadata = MetaData()
records = Table(
    "calculations",
    metadata,
    Column("id", Uuid, primary_key=True),
    Column("operation", String(32), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("inputs", JSON, nullable=False),
    Column("result", JSON, nullable=False),
)


@asynccontextmanager
async def lifespan(app):
    metadata.create_all(engine)
    yield
    engine.dispose()


app = FastAPI(
    title="Cargo • Расчёт доставки",
    version="1.0.0",
    lifespan=lifespan,
    description="Учебные тарифы в рублях. Начните с /api/quote. Все расчёты сохраняются. Дробные результаты передаются строками для сохранения точности. Не вводите персональные данные.",
    docs_url=None,
    redoc_url=None,
    swagger_ui_parameters={"defaultModelsExpandDepth": -1},
)


app.mount(
    "/assets", StaticFiles(directory=str(files("swagger_ui") / "static")), name="assets"
)


@app.get("/", include_in_schema=False)
def root():
    return RedirectResponse("/docs")


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(
        openapi_url="/openapi.json",
        title=app.title,
        swagger_js_url="/assets/swagger-ui-bundle.js",
        swagger_css_url="/assets/swagger-ui.css",
        swagger_favicon_url="/assets/favicon-32x32.png",
        swagger_ui_parameters=app.swagger_ui_parameters,
    )


class Receipt(m.BaseModel):
    id: UUID
    operation: str
    created_at: datetime
    inputs: dict
    result: dict[str, str | int]


def save(operation, data, result):
    row = {
        "id": uuid4(),
        "operation": operation,
        "created_at": datetime.now(UTC),
        "inputs": data.model_dump(mode="json"),
        "result": jsonable_encoder(
            result, custom_encoder={m.Decimal: lambda x: format(x, "f")}
        ),
    }
    with engine.begin() as conn:
        conn.execute(records.insert().values(**row))
    return row


@app.get("/health", tags=["Система"], summary="Проверка соединения с БД")
def health():
    with engine.connect() as conn:
        conn.execute(select(records.c.id).limit(1))
    return {"status": "ok"}


@app.get(
    "/api/history/{record_id}",
    tags=["История"],
    summary="Найти расчёт по UUID",
    response_model=Receipt,
)
def history(record_id: UUID):
    with engine.connect() as conn:
        row = (
            conn.execute(select(records).where(records.c.id == record_id))
            .mappings()
            .first()
        )
    if row is None:
        raise HTTPException(404, "Расчёт не найден")
    row = dict(row)
    timestamp = row["created_at"]
    if timestamp.tzinfo is None:  # SQLite stores our UTC timestamps without an offset
        timestamp = timestamp.replace(tzinfo=UTC)
    row["created_at"] = timestamp.astimezone(UTC)
    return row


@app.post(
    "/api/quote",
    tags=["Расчёты"],
    summary="Полная смета доставки",
    response_model=Receipt,
    status_code=201,
)
def quote(data: m.Order):
    """Введите размеры одного места, вес и стоимость всей партии. Итого = перевозка − скидка + страховка + упаковка + хранение."""
    value = calc.quote(**data.model_dump())
    return save("quote", data, value)


@app.post(
    "/api/transit",
    tags=["Расчёты"],
    summary="Срок перевозки",
    response_model=Receipt,
    status_code=201,
)
def transit(data: m.Route):
    """Один день обработки и один день на каждые начатые 600 км. Хранение не входит."""
    value = calc.transit(**data.model_dump())
    return save("transit", data, {"transit_days": value})


@app.post(
    "/api/discount",
    tags=["Расчёты"],
    summary="Скидка за объём заказа",
    response_model=Receipt,
    status_code=201,
)
def discount(data: m.Rebate):
    """От 10 мест 5%, от 20 мест 10% от базовой стоимости."""
    value = calc.discount(**data.model_dump())
    return save("discount", data, {"discount_rub": value})


@app.post(
    "/api/storage",
    tags=["Расчёты"],
    summary="Складское хранение",
    response_model=Receipt,
    status_code=201,
)
def storage(data: m.Warehouse):
    """Первые два дня бесплатно, далее 25 ₽ за место в день."""
    value = calc.storage(**data.model_dump())
    return save("storage", data, {"storage_rub": value})


@app.post(
    "/api/packaging",
    tags=["Расчёты"],
    summary="Стоимость упаковки",
    response_model=Receipt,
    status_code=201,
)
def packaging(data: m.Packing):
    """Плёнка 60 ₽, коробка 150 ₽ за место. Без упаковки 0 ₽."""
    value = calc.packaging(**data.model_dump())
    return save("packaging", data, {"packaging_rub": value})


@app.post(
    "/api/insurance",
    tags=["Расчёты"],
    summary="Страхование груза",
    response_model=Receipt,
    status_code=201,
)
def insurance(data: m.Value):
    """0,5% объявленной стоимости всей партии."""
    value = calc.insurance(**data.model_dump())
    return save("insurance", data, {"insurance_rub": value})


@app.post(
    "/api/freight",
    tags=["Расчёты"],
    summary="Базовая стоимость перевозки",
    response_model=Receipt,
    status_code=201,
)
def freight(data: m.Shipping):
    """0,04 ₽ за кг на км, минимум 350 ₽ до скидки."""
    value = calc.freight(**data.model_dump())
    return save("freight", data, {"freight_rub": value})


@app.post(
    "/api/chargeable",
    tags=["Расчёты"],
    summary="Расчётный вес",
    response_model=Receipt,
    status_code=201,
)
def chargeable(data: m.Weights):
    """Больший из двух весов округляется вверх до целого кг."""
    value = calc.chargeable(**data.model_dump())
    return save("chargeable", data, {"chargeable_kg": value})


@app.post(
    "/api/dimensional",
    tags=["Расчёты"],
    summary="Объёмный вес",
    response_model=Receipt,
    status_code=201,
)
def dimensional(data: m.Size):
    """Каждый кубометр соответствует 200 кг."""
    value = calc.dimensional(**data.model_dump())
    return save("dimensional", data, {"dimensional_kg": value})


@app.post(
    "/api/volume",
    tags=["Расчёты"],
    summary="Объём партии",
    response_model=Receipt,
    status_code=201,
)
def volume(data: m.Dimensions):
    """Габариты одного места в сантиметрах перемножаются с количеством мест и делятся на миллион."""
    value = calc.volume(**data.model_dump())
    return save("volume", data, {"volume_m3": value})
