"""Calculation-only reference versioning and live company terms."""
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest

from use_cases import estimation_material_context as reader, sheet_editor_catalog as editor


class Catalog:
    supabase_url = "test://a"
    updated = "v1"
    count = 2
    version = "edition"
    price = 15
    local = 10
    fails = False

    def __init__(self):
        self.calls = []

    def table(self, name):
        assert name == "market_material_model_prices"
        return self

    def select(self, columns, count):
        assert count == "exact" and columns == "catalog_version,updated_at"
        return self

    def eq(self, key, value):
        assert (key, value) in (("market_code", "IL"), ("status", "active"))
        return self

    def order(self, field, desc):
        assert desc and field == "updated_at"
        return self

    def limit(self, n):
        assert n == 1
        return self

    def execute(self):
        if self.fails:
            raise RuntimeError("stamp unavailable")
        return SimpleNamespace(count=self.count, data=[dict(catalog_version=self.version, updated_at=self.updated)])

    def rpc(self, name, params):
        assert name == "get_sheet_editor_catalog"
        company = params["p_company_id"]
        self.calls.append((self.supabase_url, company))
        rows = [dict(canonical_name="Panel", family_code="mdf_hdf", specifications={},
                     prices=[dict(price=self.price)], supply_formats=[]) for _ in range(self.count)]
        data = dict(company_id=company, rules=[1], revision=f"{self.price}/{self.count}",
                    catalogs=dict(reference_positions=rows, material_families=[dict(family_id=1, family_code="mdf_hdf")],
                                  material_pricing_policies=[dict(family_id=1)], material_default_variants=[]))
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=data))


@pytest.fixture
def catalog(monkeypatch):
    from use_cases import estimation_additions
    reader._reference.clear()
    editor._read.clear()
    editor._warm_jobs.clear()
    monkeypatch.setattr(estimation_additions, "additional_catalog", lambda _: [])
    def rows(client, table, *, filters):
        if table == "company_material_offers":
            return [dict(company_id=filters["company_id"], price=client.local)]
        return []
    monkeypatch.setattr(reader, "_rows", rows)
    yield Catalog()
    reader._reference.clear()
    editor._read.clear()
    editor._warm_jobs.clear()


def current(catalog, company="a"):
    return reader.build_estimation_material_context(catalog, company,
        parts_report=dict(objects={}, estimation_version=reader.VERSION))


def test_stamp_refreshes_changed_price_and_removed_positions(catalog):
    first = current(catalog)
    first["catalogs"]["reference_positions"].clear()
    again = current(catalog)
    assert len(again["catalogs"]["reference_positions"]) == 2 and len(catalog.calls) == 1
    catalog.updated, catalog.price = "v2", 45
    changed = current(catalog)
    assert changed["catalogs"]["reference_positions"][0]["prices"][0]["price"] == 45
    assert changed["catalog_revision"]["reference"] != first["catalog_revision"]["reference"]
    catalog.count = 1
    assert len(current(catalog)["catalogs"]["reference_positions"]) == 1
    catalog.version = "new"
    current(catalog)
    assert len(catalog.calls) == 4
    catalog.fails = True
    assert reader._versioned_reference(catalog, "a") is None


def test_company_database_and_query_isolation_and_live_terms(catalog, monkeypatch):
    old = current(catalog)
    catalog.local = 20
    new = current(catalog)
    assert len(catalog.calls) == 1
    assert new["catalogs"]["offers"] == [dict(company_id="a", price=20)]
    assert new["catalog_revision"]["terms"] != old["catalog_revision"]["terms"]
    assert current(catalog, "b")["catalogs"]["offers"][0]["company_id"] == "b"
    catalog.supabase_url = "test://b"
    current(catalog)
    monkeypatch.setattr(reader, "CATALOG_QUERY", "changed")
    current(catalog)
    assert len(catalog.calls) == 4


def test_concurrent_cold_calculations_share_one_snapshot(catalog):
    with ThreadPoolExecutor(max_workers=3) as pool:
        values = list(pool.map(current, [catalog] * 3))
    assert len(catalog.calls) == 1
    assert values[0] == values[1] == values[2]
