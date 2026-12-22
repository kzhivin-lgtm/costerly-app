"""Compatibility entry for stored Labor 12 runs."""
from use_cases.estimation_source_evidence import (
    coords, local_box, orientation, private, render, mask, encode, front_crop,
    _context_only_views, prepare as _prepare,
)


def prepare(pdf, registry, inputs, company, run, *, detection_audit=None):
    return _prepare(pdf, registry, inputs, company, run, detection_audit=detection_audit,
                    crop_reader=front_crop)
