import re

import pytest

from agents import prompt_loader as loader
from agents.schemas.detection_visual_map_schema import DETECTION_VIEW_KINDS


def test_guidance_defines_every_existing_type_once_without_a_new_taxonomy():
    guidance = loader.DETECTION_VIEW_TYPE_GUIDANCE_PATH.read_text()
    definitions = re.findall(r"^- `([^`]+)`:", guidance, re.MULTILINE)
    assert len(definitions) == len(set(definitions)) == 36
    assert set(definitions) == set(DETECTION_VIEW_KINDS)


@pytest.mark.parametrize("load", [
    loader.load_detection_v5_discovery_prompt,
    loader.load_detection_v5_proposal_prompt,
    loader.load_detection_v5_source_degraded_pairwise_inventory_prompt,
])
def test_all_discovery_inventory_paths_share_one_selection_contract(load):
    guidance = loader.DETECTION_VIEW_TYPE_GUIDANCE_PATH.read_text().strip()
    prompt = load()
    assert prompt.endswith(guidance)
    assert prompt.count("## Detection 9.1: choosing an existing view type") == 1


def test_render_medium_variants_keep_their_existing_priority_rules():
    default = loader.load_detection_v5_proposal_prompt()
    shaded = loader.load_detection_v5_proposal_prompt(ada_shaded_render_rule=True)
    assert "solid shaded surfaces" not in default
    assert "solid shaded surfaces" in shaded
    assert default.split("## Detection 9.1:")[1] == shaded.split("## Detection 9.1:")[1]
    assert "route-specific medium rule takes priority" in default


def test_projection_guidance_does_not_turn_size_or_open_shelves_into_identity():
    prompt = loader.load_detection_v5_proposal_prompt()
    assert "complete item drawn smaller than its neighbor is still an overall view" in prompt
    assert "Visible shelves or an open interior alone are not a cut" in prompt
    assert "type describes a depiction, not its physical ownership or object count" in prompt
    assert "line drawings even without dimensions" in prompt


def test_membership_and_proof_audit_loaders_do_not_receive_discovery_type_rules():
    for load in [loader.load_detection_v5_membership_prompt, loader.load_detection_v5_review_prompt,
                 loader.load_detection_v848_technical_membership_prompt,
                 loader.load_detection_v5_source_degraded_pairwise_audit_prompt,
                 loader.load_detection_v5_source_degraded_pairwise_structural_admission_audit_prompt]:
        assert "Detection 9.1: choosing" not in load()
