from decimal import Decimal as D

import pytest

from app import calculations as c


@pytest.mark.parametrize(
    "fn,args,expected",
    [
        (c.volume, (1, 1, 1, 1), "0.000001"),
        (c.volume, (50, 40, 30, 10), "0.6"),
        (c.volume, (500, 500, 500, 1000), "125000"),
        (c.dimensional, ("0.001",), "0.2"),
        (c.dimensional, ("1",), "200"),
        (c.dimensional, ("0.000001",), "0.0002"),
        (c.chargeable, ("10", "10"), 10),
        (c.chargeable, ("20.001", "2"), 21),
        (c.chargeable, ("1", "1.01"), 2),
        (c.chargeable, ("0.001", "0.1"), 1),
        (c.freight, (1, 1), 350),
        (c.freight, (8750, 1), 350),
        (c.freight, (8751, 1), "350.04"),
        (c.freight, (800, 120), 3840),
        (c.insurance, ("0",), 0),
        (c.insurance, ("1",), "0.01"),
        (c.insurance, ("0.99",), 0),
        (c.insurance, ("50000",), 250),
        (c.storage, (0, 5), 0),
        (c.storage, (2, 10), 0),
        (c.storage, (3, 10), 250),
        (c.storage, (4, 2), 100),
        (c.discount, ("1000", 9), 0),
        (c.discount, ("1000", 10), 50),
        (c.discount, ("1000", 19), 50),
        (c.discount, ("1000", 20), 100),
        (c.discount, ("1.05", 20), "0.11"),
        (c.transit, (1,), 2),
        (c.transit, (600,), 2),
        (c.transit, (601,), 3),
        (c.transit, (1200,), 3),
    ],
)
def test_formula(fn, args, expected):
    assert fn(*(D(x) if isinstance(x, str) else x for x in args)) == D(expected)


@pytest.mark.parametrize(
    "kind,count,expected", [("none", 10, 0), ("film", 1, 60), ("box", 3, 450)]
)
def test_packaging(kind, count, expected):
    assert c.packaging(count, kind) == expected


@pytest.mark.parametrize(
    "pieces,actual,km,value,kind,days,total",
    [
        (10, 90, 800, 50000, "film", 3, 4748),
        (1, 1, 1, 0, "none", 0, 350),
        (20, 300, 1000, 0, "box", 2, 13800),
        (1, 100, 100, 1000, "none", 4, 455),
    ],
)
def test_quote(pieces, actual, km, value, kind, days, total):
    result = c.quote(50, 40, 30, pieces, D(actual), km, D(value), kind, days)
    assert result["total_rub"] == total
