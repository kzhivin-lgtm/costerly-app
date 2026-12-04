"""Replay saved recognition through real material, cost, Project and export code.

All inputs are local snapshots. Network calls and production writes are forbidden.
The case manifest contains source paths, never per-document business rules.
"""
from __future__ import annotations
import argparse
from copy import deepcopy
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import re
import socket
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path: sys.path.insert(0, str(ROOT))


def cents(value):
    return Decimal(str(value)).quantize(Decimal('.01'), rounding=ROUND_HALF_UP)


def total(rows, field='total'):
    return sum((cents(row[field]) for row in rows if row.get(field) is not None), Decimal(0))


def run_case(case, catalog_context, machinery, cost_context, output):
    import pandas as pd
    import pymupdf
    from use_cases.estimation_cb_material_demand import calculate_cb_materials
    from use_cases.material_engine_adapter import settle_material_purchases, object_purchase_key
    from use_cases import estimation as e
    from use_cases.proposal_summary import summary_rows, build_summary_xlsx, SUMMARY_TEMPLATE
    from use_cases.proposal_pdf import build_proposal_pdf
    from use_cases.proposal_document import money
    report = json.loads(Path(case['report']).read_text())
    inputs = json.loads(Path(case['inputs']).read_text())
    # Raw recognition controls precede the normal runtime transport envelope.
    # Add that envelope from immutable inputs, leaving recognition untouched.
    run_id = inputs[0].get('run_id') or inputs[0]['input_payload']['run_id']
    report.setdefault('run_id', run_id)
    report.setdefault('estimate_id', str(run_id) + ':verification')
    report.setdefault('input_ids', [item['input_id'] for item in inputs])
    result = calculate_cb_materials(parts_report=report, input_rows=inputs, catalog_context=catalog_context)
    initial = result['material_plan']
    facts = result['facts_by_object']
    all_receipts = []
    initial_hours = {}
    for mode in ('initial', 'reopened', 'manual'):
        plan = deepcopy(initial)
        if mode == 'reopened': plan = settle_material_purchases(plan)
        if mode == 'manual' and plan['lines']:
            stock = plan['lines'][0]
            oid = stock['allocations'][0]['object_id']
            purchase = stock['object_purchases'][oid]['quantity']
            plan = settle_material_purchases(plan, overrides={object_purchase_key(oid, stock['selection_key']): {'purchase_quantity': purchase + 1}})
        saved, objects = [], []
        for oid, fact in facts.items():
            source = [{'section': 'material', 'source': 'parts_check', 'item_name': m['source_name'],
                       'object_id': oid, 'cost': 0, 'raw_agent_json': {'facts': m}} for m in fact['materials']]
            lines = pd.DataFrame(source)
            raw = e._material_rows_from_plan(plan, object_id=oid)
            scoped = e._object_detail_material_rows(plan, lines, oid, apply_route=False)
            primary = [row for row in scoped if not row.get('coating_recipe') and not row.get('locked')]
            assert total(raw) == total(primary), (case['name'], mode, oid, 'scope cost changed')
            def purchase_key(row):
                return row.get('sheet_stock_key') or str(row.get('purchase_quantity_line_id') or '').removeprefix('__material_purchase__:')
            for purchase in raw:
                key = purchase_key(purchase)
                matched = [row for row in primary if purchase_key(row) == key]
                assert total(matched) == cents(purchase['total']), (case['name'], mode, oid, key, 'purchase cost changed')
                assert abs(sum(row.get('purchase_quantity_value', 0) or 0 for row in matched if not row.get('purchase_excluded')) - purchase['purchase_quantity_value']) < 1e-8
            # A requested but unquoted finished set is not a second purchase.
            assert all(row.get('total') is None or purchase_key(row) in {purchase_key(p) for p in raw}
                       for row in primary)
            context = {**cost_context, 'plan': plan, 'machinery': machinery,
                       'parts': {'status': 'ready', 'payload': json.dumps(report)}}
            obj = {'object_id': oid, 'company_id': str(catalog_context['company_id']),
                   'run_id': report['run_id'], 'estimate_id': report['estimate_id'], 'quantity': fact.get('quantity', 1)}
            summary, _ = e._full_cost_summary(None, estimate_id=report['estimate_id'], obj=obj,
                lines=lines, material_batch=0, context=context, persist=False)
            assert cents(summary['materials_batch']) == total(summary['summary_materials'])
            assert cents(summary['self_cost_ex_vat']) == cents(summary['materials_batch'] + float((summary.get('labor') or {}).get('total') or 0) + (summary['overhead']['cost'] or 0))
            assert cents(summary['self_cost_total']) == cents(summary['self_cost_ex_vat'] + summary['vat_amount'])
            hours = (summary.get('labor') or {}).get('hours')
            if mode == 'initial': initial_hours[oid] = hours
            else: assert hours == initial_hours[oid], (case['name'], mode, oid, 'purchase-only change altered Labor')
            saved.append({'object_id': oid, 'source': 'object_costs_v3_1', 'raw_agent_json': summary})
            price = e._suggested_sale_price(summary['self_cost_ex_vat'], cost_context['settings'].get('sale_price_markup_percent', 30))
            quantity = fact.get('quantity', 1)
            objects.append({'object_key': oid, 'name': 'Object '+str(len(objects)+1), 'quantity': quantity,
                'status': 'review_required' if summary['partial'] else 'completed', 'self_cost_unit': summary['self_cost_ex_vat'],
                'sale_price_unit': price, 'sale_price_total': e._line_total(price, quantity)})
        assert total(initial['lines'], 'total_cost') == total(initial['object_material_costs'], 'cost_ex_vat')
        assert total(plan['lines'], 'total_cost') == total(plan['object_material_costs'], 'cost_ex_vat')
        assert len({line['selection_key'] for line in plan['lines']}) == len(plan['lines'])
        for stock in plan['lines']:
            assert cents(stock['total_cost']) == total(list(stock['object_purchases'].values()))
            assert abs(stock['purchase_quantity'] - sum(p['quantity'] for p in stock['object_purchases'].values())) < 1e-8
        project_costs, summary = e._objects_project_pricing(objects, vat_percent=cost_context['settings'].get('vat_percent', 18))
        snapshot = json.loads(json.dumps({'rows': objects, 'project_costs': project_costs, 'summary': summary,
            'version_number': 1, 'document': {'summary_template': SUMMARY_TEMPLATE, 'issued_at': '2026-12-04T17:00:00Z',
                'project': {'project_name': 'Material Verification'}, 'timezone': 'Asia/Jerusalem'},
            'calculation': {'material_plan': {'plan_payload': plan}, 'lines': saved}}, default=str))
        frozen = sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
        materials, labor = summary_rows(snapshot)
        assert total(materials) == sum(cents(row['raw_agent_json']['materials_batch']) for row in saved)
        folder = output / case['name'] / mode; folder.mkdir(parents=True, exist_ok=True)
        (folder/'snapshot.json').write_text(json.dumps(snapshot, ensure_ascii=False, indent=2))
        (folder/'summary.xlsx').write_bytes(build_summary_xlsx(snapshot=snapshot))
        pdf = build_proposal_pdf(profile={'company_name': 'Verification'}, project_name='Material Verification', partner_name='', client_name='', snapshot=snapshot)
        (folder/'proposal.pdf').write_bytes(pdf)
        with pymupdf.open(stream=pdf, filetype='pdf') as document:
            text = '\n'.join(page.get_text() for page in document)
            assert 'Project Total' in text
            assert re.sub(r'\s+', '', money(summary['total'])).lstrip('₪') in re.sub(r'\s+', '', text)
            if mode == 'initial': document[0].get_pixmap(matrix=pymupdf.Matrix(1.2, 1.2)).save(str(folder/'proposal.png'))
        assert frozen == sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
        receipt = {'mode': mode, 'status': 'passed', 'objects': len(facts),
            'source_pdf_sha256': report.get('source_pdf_sha256'), 'purchases': len(plan['lines']),
            'authorities': sorted({line['authority'] for line in plan['lines']}),
            'known_purchase_cost': str(total(plan['lines'], 'total_cost')), 'project_total': summary['total'],
            'partial_objects': sum(bool(row['raw_agent_json']['partial']) for row in saved),
            'unresolved_requirements': len(plan['unresolved_requirement_ids']), 'frozen_sha256': frozen}
        all_receipts.append(receipt)
    return all_receipts


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--case', help='Run one manifest case during diagnosis')
    args = parser.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    config = json.loads(args.manifest.read_text())
    context = json.loads(Path(config['catalog']).read_text())
    machinery = json.loads(Path(config['machinery']).read_text())
    cost = json.loads(Path(config['cost_context']).read_text())
    results = []
    with patch.object(socket.socket, 'connect', side_effect=AssertionError('Replay forbids network and production writes')):
        for case in config['cases']:
            if args.case and case['name'] != args.case: continue
            for tier in ('company', 'israel_reference', 'assumption'):
                catalog = deepcopy(context)
                if tier != 'company': catalog['catalogs'].update(items=[], offers=[], supplier_operation_offers=[])
                if tier == 'assumption': catalog['catalogs'].update(reference_positions=[], finished_mirror_offers=[], israel_operation_prices=[])
                witness = {**case, 'name': case['name']+'-'+tier}
                receipt = {'case': witness['name'], 'requested_tier': tier,
                           'checks': run_case(witness, catalog, machinery, cost, args.output)}
                results.append(receipt)
                (args.output/'receipt.json').write_text(json.dumps({'cases': results, 'production_writes': 0, 'network_calls': 0}, indent=2))
                print(json.dumps({'case': witness['name'], 'status': 'passed', 'checks': len(receipt['checks'])}), flush=True)
    return 0

if __name__ == '__main__': raise SystemExit(main())
