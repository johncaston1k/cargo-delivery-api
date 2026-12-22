"""Учебный тариф. Суммы в рублях, размеры в см."""

from decimal import ROUND_CEILING, ROUND_HALF_UP
from decimal import Decimal as D


def money(value):
    return value.quantize(D("0.01"), rounding=ROUND_HALF_UP)


def volume(length_cm, width_cm, height_cm, pieces):
    return D(length_cm * width_cm * height_cm * pieces) / 1_000_000


def dimensional(volume_m3):
    return volume_m3 * 200


def chargeable(actual_kg, dimensional_kg):
    return int(max(actual_kg, dimensional_kg).to_integral_value(rounding=ROUND_CEILING))


def freight(distance_km, chargeable_kg):
    return money(max(D(350), D("0.04") * distance_km * chargeable_kg))


def insurance(value_rub):
    return money(value_rub * D("0.005"))


def packaging(pieces, kind):
    return D(pieces * {"none": 0, "film": 60, "box": 150}[kind])


def storage(days, pieces):
    return D(max(days - 2, 0) * pieces * 25)


def discount(freight_rub, pieces):
    rate = D("0.10") if pieces >= 20 else D("0.05") if pieces >= 10 else D(0)
    return money(freight_rub * rate)


def transit(distance_km):
    return 1 + (distance_km + 599) // 600


def quote(
    length_cm,
    width_cm,
    height_cm,
    pieces,
    actual_kg,
    distance_km,
    value_rub,
    kind,
    days,
):
    size = volume(length_cm, width_cm, height_cm, pieces)
    dim = dimensional(size)
    weight = chargeable(actual_kg, dim)
    base = freight(distance_km, weight)
    saved = discount(base, pieces)
    cover = insurance(value_rub)
    pack = packaging(pieces, kind)
    warehouse = storage(days, pieces)
    return {
        "volume_m3": size,
        "dimensional_kg": dim,
        "chargeable_kg": weight,
        "freight_rub": base,
        "discount_rub": saved,
        "insurance_rub": cover,
        "packaging_rub": pack,
        "storage_rub": warehouse,
        "transit_days": transit(distance_km),
        "total_rub": base - saved + cover + pack + warehouse,
    }
