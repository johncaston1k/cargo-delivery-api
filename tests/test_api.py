import os
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select

from app import main


@pytest.fixture(scope="module")
def client(tmp_path_factory):
    url = os.getenv("TEST_DATABASE_URL") or "sqlite:///" + str(
        tmp_path_factory.mktemp("db") / "test.db"
    )
    engine = create_engine(url.replace("postgresql://", "postgresql+psycopg://", 1))
    original = main.engine
    main.engine = engine
    try:
        with TestClient(main.app) as c:
            yield c
    finally:
        main.engine = original


order = {
    "length_cm": 50,
    "width_cm": 40,
    "height_cm": 30,
    "pieces": 10,
    "actual_kg": 90,
    "distance_km": 800,
    "value_rub": 50000,
    "kind": "film",
    "days": 3,
}
cases = [
    (
        "volume",
        {"length_cm": 50, "width_cm": 40, "height_cm": 30, "pieces": 10},
        "volume_m3",
        0.6,
    ),
    ("dimensional", {"volume_m3": 0.6}, "dimensional_kg", 120),
    ("chargeable", {"actual_kg": 90, "dimensional_kg": 120}, "chargeable_kg", 120),
    ("freight", {"distance_km": 800, "chargeable_kg": 120}, "freight_rub", 3840),
    ("insurance", {"value_rub": 50000}, "insurance_rub", 250),
    ("packaging", {"pieces": 10, "kind": "film"}, "packaging_rub", 600),
    ("storage", {"pieces": 10, "days": 3}, "storage_rub", 250),
    ("discount", {"freight_rub": 3840, "pieces": 10}, "discount_rub", 192),
    ("transit", {"distance_km": 800}, "transit_days", 3),
    ("quote", order, "total_rub", 4748),
]


@pytest.mark.parametrize("name,data,key,expected", cases)
def test_round_trip(client, name, data, key, expected):
    response = client.post("/api/" + name, json=data)
    assert response.status_code == 201
    row = response.json()
    assert row["operation"] == name
    assert Decimal(row["result"][key]) == Decimal(str(expected))
    saved = client.get("/api/history/" + row["id"]).json()
    assert saved == row


@pytest.mark.parametrize("name,data,key,expected", cases)
def test_missing(client, name, data, key, expected):
    assert client.post("/api/" + name, json={}).status_code == 422


@pytest.mark.parametrize(
    "key,value",
    [
        ("length_cm", 0),
        ("pieces", True),
        ("pieces", 1.5),
        ("kind", "bag"),
        ("actual_kg", -1),
        ("distance_km", 0),
        ("days", 366),
        ("value_rub", "0.001"),
        ("extra", 1),
        ("width_cm", 501),
    ],
)
def test_invalid(client, key, value):
    with main.engine.connect() as conn:
        count = select(func.count()).select_from(main.records)
        before = conn.scalar(count)
        assert client.post("/api/quote", json={**order, key: value}).status_code == 422
        assert conn.scalar(count) == before


def test_system(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/history/" + str(uuid4())).status_code == 404
    assert client.get("/docs").status_code == 200
    assert client.get("/").status_code == 200
    assert client.get("/assets/swagger-ui-bundle.js").status_code == 200
    assert client.get("/assets/swagger-ui.css").status_code == 200
    assert (
        sum("post" in v for v in client.get("/openapi.json").json()["paths"].values())
        == 10
    )
