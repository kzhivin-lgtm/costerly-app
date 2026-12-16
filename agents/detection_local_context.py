"""Page-aware selection for secondary Membership requests. Leave primary evidence intact."""
import re

from use_cases.manufacturing_lexicon import manufacturing_signal

_ANNOTATION = re.compile(r"^\S+ P(\d+) \(")
_SCOPE = re.compile(r"^(\S+) (?:image=.*? )?\S+ SF\d+=")
_PAGE = re.compile(r"^P(\d+) (?:\[?SF\d+\]? |.*? SF\d+=)")
_ASSIGN = re.compile(r'\b(SF\d+)=("(?:[^"\\]|\\.)*"|@SF\d+)')
_ANNOTATION_REF = re.compile(r"\s*\[(SF\d+)\]\s+@(SF\d+)\s*")
_SECTIONS = ("MARKED VIEW CAPTIONS (", "SHEET ANNOTATIONS (", "PAGE OCR (")


def local_lines(text, pages, views):
    """Keep whole blocks. Resolve links back to original readings even across pages."""
    lines = text.splitlines()
    section, annotation = None, None
    blocks, packed, sources, refs = {}, {}, {}, {}
    keep = set()
    for i, line in enumerate(lines):
        if line.startswith(_SECTIONS):
            section, annotation = line.split(" (", 1)[0], None
        page = None
        if section == "SHEET ANNOTATIONS":
            if match := _ANNOTATION.match(line):
                annotation = i, int(match[1])
            elif not line.startswith("  "):
                annotation = None
            if annotation:
                page = annotation[1]
        elif section in ("MARKED VIEW CAPTIONS", "PAGE OCR"):
            if match := _PAGE.match(line):
                page = int(match[1])
            elif match := _SCOPE.match(line):
                page = views.get(match[1], (None,))[0]
        items = list(_ASSIGN.finditer(line))
        # Compact rows pack independent IDs, not a single annotation. Keep
        # quoted values (including tables) intact. Preserve unknown formats.
        unpack = bool(page and section == "PAGE OCR" and items
                      and line[items[0].start():] == " ".join(m[0] for m in items))
        if unpack:
            packed[i] = (line[:items[0].start()], items)
        group = annotation[0] if annotation else i
        if annotation:
            blocks.setdefault(group, []).append(i)
        if page is None or page in pages:
            keep.add(group)
        # Repeated sheet notes use "[ID] @source" instead of "ID=@source".
        if annotation and (link := _ANNOTATION_REF.fullmatch(line)):
            sources[link[1]] = group
            refs.setdefault(group, set()).add(link[2])
        for m in items:
            key = m[1] if unpack else group
            sources[m[1]] = key
            if page is None or page in pages:
                keep.add(key)
            if m[2].startswith("@"):
                refs.setdefault(key, set()).add(m[2][1:])
            elif manufacturing_signal(m[2]):
                keep.add(key)
        if page is not None and not items and not annotation:
            keep.add(group)
    # Resolve transitive references before dropping any unrelated blocks.
    pending = list(keep)
    while pending:
        for ref in refs.get(pending.pop(), ()):
            source = sources.get(ref)
            if source is None:
                return lines
            if source not in keep:
                keep.add(source)
                pending.append(source)
    for group, indices in blocks.items():
        if group in keep:
            keep.update(indices)
    result = []
    for i, line in enumerate(lines):
        if i in keep:
            result.append(line)
        elif i in packed:
            prefix, items = packed[i]
            selected = [m[0] for m in items if m[1] in keep]
            if selected:
                result.append(prefix + " ".join(selected))
    return result
