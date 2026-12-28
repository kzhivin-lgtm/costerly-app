"""Local C2PA evidence for the input bytes and recoverable PDF image streams."""

import io
import json
import re
from collections import defaultdict
from pathlib import Path

# Snapshot from c2pa-org/conformance-public/trust-list/C2PA-TRUST-LIST.pem.
# Updating signer trust is a reviewed 6.5 change, never a runtime download.
TRUST_LIST = Path(__file__).with_name("c2pa-trust-list.pem")
IPTC = re.compile(r"https?://cv\.iptc\.org/newscodes/digitalsourcetype/([^/]+)")


def _reader_context():
    import c2pa

    return c2pa.Context.from_dict({
        "core": {"allowed_network_hosts": [], "allow_redirects": False},
        "verify": {"verify_after_reading": True, "remote_manifest_fetch": False, "ocsp_fetch": False},
        "trust": {"anchors": [{
            "trust_kind": "manifest", "trust_uri": "system_anchors",
            "trust_anchors": TRUST_LIST.read_text(encoding="ascii"),
        }]},
    })


def _agent_name(agent):
    if isinstance(agent, dict):
        agent = agent.get("name")
    return agent.strip() if isinstance(agent, str) else ""


def _claims(store):
    """Only a trusted creation action on the active asset can establish generation."""
    state = store.get("validation_state", "unknown")
    active = store["manifests"][store["active_manifest"]]
    result = {"c2pa": state, "origin": "unknown"}
    actions = []
    for assertion in active.get("assertions", []):
        if assertion.get("label") not in ("c2pa.actions", "c2pa.actions.v2"):
            continue
        data = assertion.get("data", {})
        for row in data.get("actions", []):
            source = IPTC.fullmatch(str(row.get("digitalSourceType", "")))
            if not source:
                continue
            item = {"action": row.get("action"), "source_type": source[1]}
            agent = row.get("softwareAgent")
            index = row.get("softwareAgentIndex")
            agents = data.get("softwareAgents") or []
            if agent is None and type(index) is int and 0 <= index < len(agents):
                agent = agents[index]
            if name := _agent_name(agent):
                item["software_agent"] = name
            actions.append(item)
    result["declared_actions"] = actions
    result["claim_generators"] = [
        name for item in active.get("claim_generator_info", []) if (name := _agent_name(item))
    ]
    if state == "Trusted":
        issuer = (active.get("signature_info") or {}).get("issuer")
        if issuer:
            result["signing_issuer"] = issuer
        if any(a["action"] == "c2pa.created" and a["source_type"] == "trainedAlgorithmicMedia"
               for a in actions):
            result["origin"] = "generated_by_model"
        elif any(a["source_type"] == "compositeWithTrainedAlgorithmicMedia" or
                 (a["source_type"] == "trainedAlgorithmicMedia" and a["action"] == "c2pa.edited")
                 for a in actions):
            result["origin"] = "model_assisted"
    return result


def _read(data, mime, context):
    import c2pa

    try:
        reader = c2pa.Reader.try_create(mime, io.BytesIO(data), context=context)
        if reader is None:
            return {"origin": "unknown", "c2pa": "absent"}
        with reader:
            return _claims(json.loads(reader.json()))
    except (c2pa.C2paError, ValueError, KeyError, TypeError, AttributeError, OSError) as error:
        return {"origin": "unknown", "c2pa": "unreadable", "error": type(error).__name__}


def _image_streams(pdf, context):
    # PDF pixel planes have lost the original container. Never check re-encoded
    # bytes or promote an image's claim to the enclosing PDF.
    pages = defaultdict(set)
    missing = []
    for page in pdf:
        try:
            for xref, *_, filters, _ in page.get_images(full=True):
                pages[xref, filters].add(page.number + 1)
        except (RuntimeError, ValueError):
            missing.append(page.number + 1)
    images = []
    for (xref, filters), indices in pages.items():
        row = {"xref": xref, "pages": sorted(indices), "origin": "unknown", "c2pa": "container_unavailable"}
        if xref and filters == "DCTDecode":
            try:
                original = pdf.xref_stream_raw(xref)
                if original and original.startswith(b"\xff\xd8"):
                    row.update(_read(original, "image/jpeg", context))
            except (RuntimeError, ValueError):
                row["c2pa"] = "unreadable"
        images.append(row)
    return {"images": images, "unreadable_pages": missing}


def document_provenance(content, mime, pdf=None):
    if not content or not mime:
        return {"source": {"origin": "unknown", "c2pa": "unavailable"}}
    try:
        context = _reader_context()
    except Exception as error:
        # The native SDK can fail to load or reject its configuration. Never
        # fall back to a reader with networking or implicit signer trust.
        return {"source": {"origin": "unknown", "c2pa": "unavailable", "error": type(error).__name__}}
    with context:
        result = {"source": _read(content, mime, context)}
        if pdf is not None:
            result.update(_image_streams(pdf, context))
        return result
