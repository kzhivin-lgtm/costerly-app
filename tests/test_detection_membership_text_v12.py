from io import BytesIO
from copy import deepcopy

from PIL import Image
import pytest

from agents.anthropic_adapter import format_detection_v5_membership_handoff
from agents.detection_view_text import annotation_regions, format_supplemental_membership
from agents.detection_membership_text import context_rows, plain_table, prepare_facts
from use_cases.manufacturing_lexicon import manufacturing_signal


def box(x=0, y=0, r=90, b=40):
    return dict(top_left_x=x, top_left_y=y, bottom_right_x=r, bottom_right_y=b)


def line(i, value, source='mistral_ocr', page=1, **kw):
    return dict(dict(fact_id=f'SF{i}', page_number=page, source=source, kind='text',
                     text=value, bbox=box(), location='outside_views',
                     visual_group_id=None, annotation_ids=[]), **kw)


def test_numeric_hallucination_is_checked_against_fragmented_readings():
    seq = '/'.join(map(str, range(1,1001)))
    data = [line(1,seq),line(2,'3D', 'google_page', bbox=box(0,0,50,12)),
            line(3,'ללא קנ״מ','google_page',bbox=box(0,20,50,37))]
    snapshot = deepcopy(data)
    rows, reasons = prepare_facts(data)
    assert data == snapshot
    assert reasons == {'SF1':'unsupported_numeric_sequence'}
    assert rows == data[1:]
    assert prepare_facts(data[:1])[0] == data[:1]
    assert prepare_facts([*data, line(4,seq,'native_pdf_text')])[1] == {}
    mixed, _ = prepare_facts([line(1,'Oak 18 mm '+seq+' clear lacquer'),*data[1:]])
    assert mixed[0]['text'] == 'Oak 18 mm clear lacquer'


def test_repeated_contact_does_not_erase_materials_or_the_only_original():
    text = '<table><tr><td>' + 'www.example.org<br/>'*40 + '</td><td>Фанера 18 мм</td></tr></table>'
    rows, reasons = prepare_facts([line(1,text),line(2,'Фанера 18 мм','google_page')])
    assert reasons['SF1']=='repeated_contact'
    assert rows[0]['original_text']==text
    assert 'www.' not in rows[0]['text'] and 'Фанера 18 мм' in rows[0]['text']
    assert 'colspan=2' in plain_table('<table><tr><td colspan="2">MDF &amp; PVC</td></tr></table>')


@pytest.mark.parametrize('text', ['פירזול','veneer','Wall mounting','ТОНИРОВКА','фанера','штанга',
                                 'монтаж','VEN-01','18 мм','полки','countertop'])
def test_production_note_survives_schedule(text):
    assert manufacturing_signal(text)
    g=dict(group_id='s', page_number=1, evidence_class='document_context',
           representation_kind='schedule',bbox=box())
    assert not annotation_regions([g],[line(1,text)])[0]['administrative']
    assert annotation_regions([g],[line(1,'Issue date')])[0]['administrative']


def test_no_silent_caps():
    facts = [line(i, 'x'*180+str(i)) for i in range(30)]
    group = dict(group_id='A',page_number=1,bbox=box(),evidence_class='object_evidence')
    local = format_detection_v5_membership_handoff(visual_groups=[group],source_facts=facts)
    assert all(r['text'] in local for r in facts)
    notes = [dict(annotation_id=f'n{i}',page_number=1,bbox=box(),source_facts=[r]) for i,r in enumerate(facts)]
    shown=set()
    wire=format_supplemental_membership(facts,notes,shown_fact_ids=shown)
    assert len(shown)==len(facts)
    assert 'n29 P1' in wire and facts[-1]['text'] in wire


def test_repeated_text_requires_page_location_and_pixels_and_keeps_receipts():
    def png(x):
        image=Image.new('RGB',(100,50),'white')
        image.putpixel((x,10),(0,0,0))
        b=BytesIO()
        image.save(b,'PNG')
        return b.getvalue()
    text='Door panels in plywood 18 mm'
    rows=[line(1,text),line(2,text,page=2),line(3,text,page=3),
          line(4,text,page=4,bbox=box(1)),line(5,text.replace('18','17'),page=5)]
    frames={p:{'fusion_dimensions':dict(width=100,height=50)} for p in range(1,6)}
    result,audit=context_rows(rows,[png(5),png(5),png(6),png(5),png(5)],frames)
    assert audit['repeated_from']=={'SF2':'SF1'}
    shown=set()
    wire=format_supplemental_membership(result,[],shown_fact_ids=shown)
    assert 'P2 [SF2] text same text as [SF1]' in wire
    assert '17 mm' in wire and len(shown)==5


def test_no_global_number_deduplication():
    rows=[line(1,'550'),line(2,'550','google_page'),line(3,'550','google_page',bbox=box(100,100,140,140))]
    for row in rows:
        row.update(location='inside_view', visual_group_id='A')
    visible,audit=context_rows(rows)
    assert [x['fact_id'] for x in visible]==['SF1','SF3']
    assert audit['excluded']=={'SF2':'same_region:SF1'}
