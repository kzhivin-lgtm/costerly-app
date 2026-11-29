from copy import deepcopy
from html.parser import HTMLParser
import pytest

from ui.material_groups import material_group_key, material_group_rows, material_group_total
from ui.object_detail_view import MATERIAL_PURCHASE_COLUMNS, _section_html, material_rows_html, material_preview_rows


@pytest.mark.parametrize("row, expected", [
    ({"item":"Plywood 16 mm", "material_family":"plywood"},"panels"),
    ({"item":"Gypsum board", "material_family":"gypsum_board"},"panels"),
    ({"item":"Steel rectangular tube", "material_family":"steel"},"metal"),
    ({"item":"Aluminium sheet", "material_family":"aluminium"},"metal"),
    ({"item":"Finished mirrors", "material_family":"mirror"},"glass"),
    ({"item":"Tempered glass", "material_family":"glass"},"glass"),
    ({"item":"LED aluminium U-profile", "material_family":"hardware_electrical_component"},"hardware"),
    ({"item":"Steel hinge", "material_family":"hardware_hinge"},"hardware"),
    ({"item":"Wood lacquer", "is_coating":True},"finishes"),
    ({"item":"Packaging", "locked":True},"finishes"),
    ({"item":"Unclassified legacy purchase"},"other"),
])
def test_functional_membership_not_file_or_metal_word_only(row, expected):
    assert material_group_key(row) == expected


def sample_rows():
    return [{"item":"Plywood", "material_family":"plywood", "total":123.49},
            {"item":"Mirror", "material_family":"mirror", "total":12.49},
            {"item":"LED profile", "material_family":"hardware_electrical_component", "total":5},
            {"item":"Wood lacquer", "coating_recipe":True, "total":8},
            {"item":"Consumables", "locked":True, "total":3}]


def section(rows, **extra):
    return {"key":"material", "title":"Materials", "columns":MATERIAL_PURCHASE_COLUMNS,
            "rows":rows, **extra}


class Groups(HTMLParser):
    def __init__(self, html):
        super().__init__();self.groups=[];self.rows=[];self.totals={};self.feed(html)
    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if 'data-material-group-key' in attrs:
            self.groups.append(attrs)
        if 'data-material-preview' in attrs:
            self.rows.append(attrs)
        if 'data-material-group-total' in attrs:
            self.totals[attrs['data-material-group-total']]=attrs['data-material-group-cost']


def test_four_nonempty_groups_and_no_duplicate_or_changed_rows():
    rows=sample_rows();before=deepcopy(rows)
    grouped=material_group_rows(rows)
    assert sum(len(x) for x in grouped.values())==len(rows)
    assert sum(material_group_total(x) or 0 for x in grouped.values())==sum(x['total'] for x in rows)
    html=_section_html(section(rows));parsed=Groups(html)
    assert [x['data-material-group-key'] for x in parsed.groups if 'hidden' not in x]==['panels','glass','hardware','finishes']
    assert all('open' not in x for x in parsed.groups)
    assert len(parsed.rows)==len(rows)
    assert rows==before
    assert html.count('>Materials<')==1
    assert 'data-material-section-total>₪152<' in html


def test_structural_metal_adds_only_its_nonempty_group():
    html=_section_html(section([{'item':'Frame','material_family':'steel','total':10}]))
    assert [x['data-material-group-key'] for x in Groups(html).groups if 'hidden' not in x]==['metal']


def test_unknown_and_explicit_zero_totals_retain_rows_and_original_total():
    rows=[{'item':'Plywood unknown','material_family':'plywood','total':None},
          {'item':'Mirror zero','material_family':'mirror','total':0},
          {'item':'Legacy unusual item','total':None}]
    html=_section_html(section(rows));parsed=Groups(html)
    assert len(parsed.rows)==3
    assert 'data-material-group-total="panels">—<' in html
    assert 'data-material-group-total="glass">₪0<' in html
    assert parsed.totals['panels']==parsed.totals['metal']==''
    assert float(parsed.totals['glass'])==0
    assert 'object-detail-material-ungrouped' in html
    assert 'Other materials' not in html
    assert 'data-material-section-total>₪0<' in html


def test_untyped_and_hostile_legacy_name_is_retained_and_escaped():
    html=_section_html(section([{'item':'<script>legacy</script>','total':1}]))
    assert '<script>legacy</script>' not in html
    assert '&lt;script&gt;legacy&lt;/script&gt;' in html
    assert len(Groups(html).rows)==1


def test_empty_groups_are_hidden_and_total_contract_is_unchanged():
    html=_section_html(section([]))
    assert all('hidden' in x for x in Groups(html).groups)
    assert 'data-material-section-total>₪0<' in html


def test_row_receipt_retains_ids_preview_payload_and_ui_group_attribute():
    row={'item':'LED aluminium profile','material_family':'hardware_electrical_component','total':10,
         'required_material_line_id':'required','purchase_quantity_line_id':'purchase'}
    html=material_rows_html([row]);parsed=Groups(html)
    assert parsed.rows[0]['data-material-group']=='hardware'
    assert 'data-line-id="required"' in html and 'data-line-id="purchase"' in html
    projected=material_preview_rows({'sections':[section([row])]})
    assert projected[0]['total']==10
    assert 'material_family' not in projected[0]  # Existing receipt contract remains unchanged.
