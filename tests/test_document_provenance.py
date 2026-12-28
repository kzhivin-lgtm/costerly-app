import datetime
import io
from unittest.mock import patch

import c2pa
import pymupdf
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID
from PIL import Image

from agents import document_provenance as dp


def _signed_asset(mime="image/jpeg"):
    """Issue an ephemeral test chain. The production trust list must reject it."""
    now = datetime.datetime.now(datetime.timezone.utc)
    ca, leaf = (ec.generate_private_key(ec.SECP256R1()) for _ in range(2))

    def subject(name):
        return x509.Name([x509.NameAttribute(NameOID.ORGANIZATION_NAME, "Unit fixture"),
                          x509.NameAttribute(NameOID.COMMON_NAME, name)])

    def certificate(key):
        root = key is ca
        builder = (x509.CertificateBuilder()
                   .subject_name(subject("Root" if root else "Signer"))
                   .issuer_name(subject("Root"))
                   .public_key(key.public_key()).serial_number(x509.random_serial_number())
                   .not_valid_before(now - datetime.timedelta(days=1))
                   .not_valid_after(now + datetime.timedelta(days=1))
                   .add_extension(x509.BasicConstraints(root, None), critical=True)
                   .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
                   .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()), False)
                   .add_extension(x509.KeyUsage(not root, False, False, False, False, root,
                                                root, None, None), True))
        if not root:
            builder = builder.add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.EMAIL_PROTECTION]), False)
        return builder.sign(ca, hashes.SHA256()).public_bytes(serialization.Encoding.PEM)

    root = certificate(ca)
    info = c2pa.C2paSignerInfo(
        c2pa.C2paSigningAlg.ES256, certificate(leaf) + root,
        leaf.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                           serialization.NoEncryption()), None)
    source, destination = io.BytesIO(), io.BytesIO()
    if mime == "application/pdf":
        with pymupdf.open() as pdf:
            pdf.new_page()
            source.write(pdf.tobytes())
    else:
        Image.new("RGB", (32, 16), "red").save(source, format="JPEG")
    source.seek(0)
    manifest = {
        "title": "Fixture", "format": mime,
        "assertions": [{"label": "c2pa.actions.v2", "data": {"actions": [{
            "action": "c2pa.created", "softwareAgent": {"name": "Example model"},
            "digitalSourceType": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia",
        }]}}],
    }
    with c2pa.Signer.from_info(info) as signer, c2pa.Builder(manifest) as builder:
        builder.sign(signer, mime, source, destination)
    return destination.getvalue(), root.decode("ascii")


def test_signed_pdf_generation_is_retained_in_document_context():
    from agents.membership_context import build_document_context, format_document_context

    signed, root = _signed_asset("application/pdf")
    with patch.object(dp, "TRUST_LIST") as trust:
        trust.read_text.return_value = root
        context = build_document_context(content=signed, page_numbers=[1], islands={}, readings=[],
                                         lines=[], overviews=set())
    assert context["provenance"]["source"]["origin"] == "generated_by_model"
    assert "Example model" not in format_document_context(context)


def test_real_signed_asset_needs_a_trusted_issuer_and_stays_separate_inside_pdf():
    signed, root = _signed_asset()
    unsupported = dp.document_provenance(signed, "image/jpeg")["source"]
    assert unsupported["c2pa"] == "Valid" and unsupported["origin"] == "unknown"
    with patch.object(dp, "TRUST_LIST") as trust:
        trust.read_text.return_value = root
        verified = dp.document_provenance(signed, "image/jpeg")["source"]
        assert verified["c2pa"] == "Trusted" and verified["origin"] == "generated_by_model"
        assert verified["declared_actions"][0]["software_agent"] == "Example model"
        modified = signed.replace(b"Example model", b"Changed model")
        bad = dp.document_provenance(modified, "image/jpeg")["source"]
        assert bad["c2pa"] == "Invalid" and bad["origin"] == "unknown"
        with pymupdf.open() as doc:
            area = pymupdf.Rect(10, 10, 106, 58)
            ref = doc.new_page().insert_image(area, stream=signed)
            doc.new_page().insert_image(area, xref=ref)
            content = doc.tobytes()
        with pymupdf.open(stream=content) as doc:
            embedded = dp.document_provenance(content, "application/pdf", doc)
        assert embedded["source"] == {"origin": "unknown", "c2pa": "absent"}
        assert embedded["images"] == [{"xref": ref, "pages": [1, 2], **verified}]


def test_only_active_trusted_creation_with_explicit_iptc_source_qualifies():
    def assertion(action, source):
        return {"assertions": [{"label": "c2pa.actions", "data": {
            "softwareAgents": [{"name": "Any vendor"}],
            "actions": [{"action": action, "softwareAgentIndex": 0,
                         "digitalSourceType": "https://cv.iptc.org/newscodes/digitalsourcetype/" + source}],
        }}]}

    def classify(action, source):
        return dp._claims({
            "validation_state": "Trusted", "active_manifest": "target",
            "manifests": {"ingredient": assertion("c2pa.created", "trainedAlgorithmicMedia"),
                          "target": assertion(action, source)},
        })

    for source in ("digitalCapture", "algorithmicallyEnhanced", "algorithmicMedia", "fake/trainedAlgorithmicMedia"):
        assert classify("c2pa.created", source)["origin"] == "unknown"
    assert classify("c2pa.edited", "trainedAlgorithmicMedia")["origin"] == "model_assisted"
    assert classify("c2pa.placed", "compositeWithTrainedAlgorithmicMedia")["origin"] == "model_assisted"
    assert classify("c2pa.opened", "trainedAlgorithmicMedia")["origin"] == "unknown"
    proof = classify("c2pa.created", "trainedAlgorithmicMedia")
    assert proof["origin"] == "generated_by_model"
    assert proof["declared_actions"][0]["software_agent"] == "Any vendor"


def test_offline_settings_and_failure_do_not_create_false_claims():
    with patch.object(c2pa.Context, "from_dict") as make:
        dp._reader_context()
        settings = make.call_args.args[0]
        assert settings["core"]["allowed_network_hosts"] == []
        assert settings["verify"]["remote_manifest_fetch"] is False
        assert settings["verify"]["ocsp_fetch"] is False
        assert settings["verify"]["verify_after_reading"] is True
    with patch.object(dp, "_reader_context", side_effect=OSError("missing dependency")):
        value = dp.document_provenance(b"image", "image/png")["source"]
        assert value["origin"] == "unknown" and value["c2pa"] == "unavailable"
    assert dp.document_provenance(b"corrupt", "image/jpeg")["source"]["origin"] == "unknown"
