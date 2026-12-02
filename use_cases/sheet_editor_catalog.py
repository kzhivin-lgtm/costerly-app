"""Prepared database catalog, scoped to one company and reused by Object cards."""
from copy import deepcopy
from collections import OrderedDict
from threading import Lock
from time import monotonic
from concurrent.futures import Future
import streamlit as st


@st.cache_data(ttl=60, max_entries=8, show_spinner=False)
def _read(_client, company_id):
    result = _client.rpc('get_sheet_editor_catalog', {'p_company_id': company_id}).execute().data
    if not isinstance(result, dict) or result.get('company_id') != company_id or not result.get('rules'):
        raise ValueError('The owning material catalog is not available')
    return result


def load_sheet_editor_catalog(client, company_id, *, fresh=False):
    # Some legacy/local providers have no RPC surface. Their explicit editor
    # request keeps its existing compatible read path; production uses the RPC.
    if not callable(getattr(client, 'rpc', None)):
        return None
    company_id = str(company_id)
    if fresh:
        _read.clear(client, company_id)
    result = _read(client, company_id)
    if fresh and result.get('catalogs'):
        from use_cases.estimation_additions import additional_catalog
        result = {**result, '_additional_options':additional_catalog(result)}
    if fresh:
        lock,jobs = _warm_jobs()
        with lock:
            future=Future();future.set_result(result);jobs[company_id]=(monotonic(),future);jobs.move_to_end(company_id)
            while len(jobs)>8:jobs.popitem(last=False)
    return result


@st.cache_resource(show_spinner=False)
def _warm_jobs():
    return Lock(), OrderedDict()


def warm_sheet_editor_catalog(client, company_id):
    """One company-scoped preparation per minute, never awaited by navigation.

    Triggered by initial material estimation or an owned cold card. Reuses the
    existing bounded material executor. Completion fills shared ready data; it
    does not rerun a page or continue a cancelled view interaction.
    """
    if not callable(getattr(client, 'rpc', None)):
        return None
    from use_cases.estimation_runtime import _MATERIAL_PLAN_EXECUTOR
    company_id=str(company_id);lock,jobs=_warm_jobs()
    with lock:
        if company_id in jobs:
            started,future=jobs[company_id]
            if monotonic()-started<60 and not (future.done() and future.exception()):
                return future
        if sum(not item[1].done() for item in jobs.values())>=2:
            return None
        future=_MATERIAL_PLAN_EXECUTOR.submit(_prepare_catalog,client,company_id)
        jobs[company_id]=(monotonic(),future);jobs.move_to_end(company_id)
        while len(jobs)>8:jobs.popitem(last=False)
        return future


def _prepare_catalog(client, company_id):
    catalog=load_sheet_editor_catalog(client,company_id)
    if not catalog.get('catalogs'):return catalog
    from use_cases.estimation_additions import additional_catalog
    return {**catalog,'_additional_options':additional_catalog(catalog)}


def family_context(catalog, family):
    source=catalog['catalogs'];families=[r for r in source['material_families'] if r['family_code']==family]
    ids={r['family_id'] for r in families}
    items=[r for r in source['items'] if (r.get('specifications') or {}).get('material_family')==family]
    item_ids={r['company_material_id'] for r in items}
    return {'company_id':catalog['company_id'],'families':{family},'catalogs':{
        'material_families':families,'items':items,
        'offers':[r for r in source['offers'] if r['company_material_id'] in item_ids],
        'reference_positions':[r for r in source['reference_positions'] if r['family_code']==family],
        'material_pricing_policies':[r for r in source['material_pricing_policies'] if r['family_id'] in ids],
        'material_default_variants':[r for r in source['material_default_variants'] if r['family_id'] in ids]}}


@st.cache_data(ttl=60, max_entries=256, show_spinner=False)
def _options(company_id, revision, group, _catalog):
    from use_cases.estimation_sheet_materials import available_choices
    from use_cases.estimation_front_panels import FRONT_MATERIALS
    families = {group['family'], *(value[1] for value in FRONT_MATERIALS.values())}
    return available_choices(group, {family: family_context(_catalog, family) for family in families},
                             rules=_catalog['rules'])


def attach_sheet_options(rows, catalog):
    if not catalog:
        return rows
    for row in rows:
        if group := row.get('sheet_scope'):
            group['options'] = deepcopy(_options(catalog['company_id'], catalog['revision'],
                                                {k: v for k, v in group.items() if k != 'options'}, catalog))
    return rows
