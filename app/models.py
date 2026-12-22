from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


Cm = Annotated[int, Field(gt=0, le=500, strict=True)]
Rub = Annotated[Decimal, Field(ge=0, le=10**14, decimal_places=2)]


class Batch(Input):
    pieces: int = Field(
        gt=0,
        le=1000,
        strict=True,
        examples=[10],
        description="Количество одинаковых мест",
    )


class Dimensions(Batch):
    length_cm: Cm = Field(examples=[50])
    width_cm: Cm = Field(examples=[40])
    height_cm: Cm = Field(examples=[30])


class Size(Input):
    volume_m3: Decimal = Field(gt=0, le=125000, decimal_places=6, examples=[0.6])


class Mass(Input):
    actual_kg: Decimal = Field(
        gt=0,
        le=25000000,
        decimal_places=3,
        examples=[90],
        description="Фактический вес всей партии, кг",
    )


class Weights(Mass):
    dimensional_kg: Decimal = Field(gt=0, le=25000000, decimal_places=6, examples=[120])


class Route(Input):
    distance_km: int = Field(gt=0, le=50000, strict=True, examples=[800])


class Shipping(Route):
    chargeable_kg: int = Field(gt=0, le=25000000, strict=True, examples=[120])


class Value(Input):
    value_rub: Rub = Field(
        examples=[50000],
        description="Объявленная стоимость партии, 0 для отказа от страховки",
    )


class Packing(Batch):
    kind: Literal["none", "film", "box"] = Field(
        examples=["film"], description="Без упаковки, плёнка или коробка"
    )


class Warehouse(Batch):
    days: int = Field(
        ge=0, le=365, strict=True, examples=[3], description="Всего дней хранения"
    )


class Rebate(Batch):
    freight_rub: Rub = Field(
        examples=[3840], description="Стоимость перевозки до скидки"
    )


class Order(Dimensions, Mass, Route, Value, Packing, Warehouse):
    model_config = ConfigDict(
        json_schema_extra={
            "example": {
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
        }
    )
