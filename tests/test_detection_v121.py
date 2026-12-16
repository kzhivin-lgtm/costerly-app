from agents import anthropic_adapter as adapter
from agents.detection_local_context import local_lines
from agents.detection_membership_coverage import recovery_plan


def test_frozen_stage_is_local_and_isolated():
    cache, calls = {}, []

    def run(value, store=cache):
        def compute():
            calls.append(value)
            return [value]
        return adapter._frozen_evidence(store, "test", value, compute)

    run(1).append(2)
    assert run(1) == [1]
    assert run(2) == [2]
    assert run(2, {}) == [2]
    assert run(2, None) == [2]
    assert calls == [1, 2, 2, 2]


def test_isolated_uncertain_view_can_extend_but_not_connect_owners():
    views = {v: (1, "section") for v in "abcd"}
    usage = {"dimension_graph_audit": {"dimension_similarity_candidates": []}}
    status = dict(a="grouped", b="grouped", c="uncertain", d="standalone")
    _, jobs = recovery_plan(status, {}, usage, {v: v.upper() for v in views}, views,
                            {frozenset("ac"), frozenset("cd")}, [], [["A", "B"], ["C"], ["D"]])
    assert jobs == [([("a", "c")], {"c"})]


def test_followup_keeps_whole_production_notes_and_cross_page_links():
    text = '\n'.join([
        'SHEET ANNOTATIONS (context and ownership only):',
        'A P2 (1, 2, 3, 4)', '  SF11="plywood"', '  SF12="inside"',
        'B P3 (1, 2, 3, 4)', '  SF13="draft"',
        'PAGE OCR (literal readings inside and outside Views):',
        'P1 text SF14=@SF15 SF16="1000"', 'P4 text SF15="other" SF17="1234"',
        'V7-001 text SF18="1000"', 'V7-002 text SF19="монтаж" SF20="unrelated"',
    ])
    out = '\n'.join(local_lines(text, {1}, {"V7-001": (1, "plan"), "V7-002": (2, "section")}))
    for i in (11, 12, 14, 15, 16, 18, 19):
        assert f"SF{i}=" in out
    for i in (13, 17, 20):
        assert f"SF{i}=" not in out
    assert "B P3" not in out


def test_secondary_sheet_note_resolves_bracketed_alias_across_pages():
    text = '\n'.join([
        'SHEET ANNOTATIONS (context and ownership only):',
        'A P1 (1, 2, 3, 4)', '  [SF11] @SF12',
        'B P2 (1, 2, 3, 4)', '  [SF12] @SF13',
        'PAGE OCR (literal readings inside and outside Views):',
        'P3 text SF13="ROOMS" SF14="unrelated"',
    ])
    out = '\n'.join(local_lines(text, {1}, {}))
    assert '[SF11] @SF12' in out and '[SF12] @SF13' in out
    assert 'SF13="ROOMS"' in out and 'SF14=' not in out
