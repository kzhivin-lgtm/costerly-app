"""Page-aware selection for secondary Membership requests. Leave primary evidence intact."""
import re

from use_cases.manufacturing_lexicon import manufacturing_signal

_ANNOTATION = re.compile(r"^\S+ P(\d+) \(")
_SCOPE = re.compile(r"^(\S+) (?:image=.*? )?\S+ SF\d+=")
_PAGE = re.compile(r"^P(\d+) (?:\[?SF\d+\]? |.*? SF\d+=)")
_ASSIGN = re.compile(r'\b(SF\d+)=("(?:[^"\\]|\\.)*"|@SF\d+)')
_ANNOTATION_REF = re.compile(r"\s*\[(SF\d+)\]\s+@(SF\d+)\s*")
_SECTIONS = ("MARKED VIEW CAPTIONS (", "SHEET ANNOTATIONS (", "PAGE OCR (")


_NUMBER = re.compile(r'"[+-]?\d+(?:[.,]\d+)?"')
_VIEW = re.compile(r"^([^|]+)\|P(\d+)\|K=[^|]+\|")
_REFERENCED = re.compile(r'@(?:SF\d+)\b')
_SINGLE = re.compile(
    r'^(?P<scope>\S+)(?: image=\S+ \(context only; text position unknown\))? '
    r'\[(?P<id>SF\d+)\] (?P<kind>text|literal:text|literal:dimension|declared_dimension_literal) '
    r'(?P<value>"(?:[^"\\]|\\.)*"|same text as \[(?P<link>SF\d+)\])$'
)
_NOTE = re.compile(r'^\s+\[(SF\d+)\] ("(?:[^"\\]|\\.)*"|same text as \[(SF\d+)\])$')
_MARK_REFS = re.compile(r'\[(SF\d+(?: SF\d+)*)\]')


def ownership_lines(text, pages, views):
    """Keep all view IDs and descriptions for cross-sheet plan references.
    Remove isolated dimensions, never numbers in captions or specifications.
    """
    lines = local_lines(text, pages, views, ownership=True)
    links = {m[0][1:] for line in lines for m in _REFERENCED.finditer(line)}
    links.update(key for line in lines if re.match(r"^P\d+:", line)
                 for match in _MARK_REFS.finditer(line) for key in match[1].split())
    for line in lines:
        if _VIEW.match(line):
            # Only consume a full, machine-delimited assignment. Quoted
            # descriptions, marks and references keep their original scope.
            for match in reversed(list(_ASSIGN.finditer(line))):
                if (match.start() and line[match.start()-1] == ";" and
                        _NUMBER.fullmatch(match[2]) and match[1] not in links):
                    line = line[:match.start()-1] + line[match.end():]
        yield line


def local_lines(text, pages, views, *, ownership=False):
    """Keep whole blocks. Resolve links back to original readings even across pages."""
    lines = text.splitlines()
    section, annotation = None, None
    blocks, packed, sources, refs = {}, {}, {}, {}
    keep = set()
    # Author item-number fields can cite bare numbers on otherwise unrelated pages.
    protected = {key for line in lines if re.match(r"^P\d+:", line)
                 for match in _MARK_REFS.finditer(line) for key in match[1].split()}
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
        # The non-compact wire format has one quoted reading per line.
        # Parse only a complete known record. Unrecognised syntax stays visible.
        if section == "PAGE OCR" and (single := _SINGLE.fullmatch(line)):
            scope = single["scope"]
            page = int(scope[1:]) if re.fullmatch(r"P\d+", scope) else views.get(scope, (None,))[0]
            sources[single["id"]] = i
            if single["link"]:
                refs.setdefault(i, set()).add(single["link"])
            if (page is None or single["id"] in protected or manufacturing_signal(single["value"])
                    or (page in pages and not (ownership and _NUMBER.fullmatch(single["value"])))):
                keep.add(i)
            continue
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
        if page is None or (page in pages and not (ownership and unpack)):
            keep.add(group)
        if annotation and (note := _NOTE.fullmatch(line)):
            sources[note[1]] = group
            if note[3]:
                refs.setdefault(group, set()).add(note[3])
            if note[1] in protected or manufacturing_signal(note[2]):
                keep.add(group)
        # Repeated sheet notes use "[ID] @source" instead of "ID=@source".
        if annotation and (link := _ANNOTATION_REF.fullmatch(line)):
            sources[link[1]] = group
            refs.setdefault(group, set()).add(link[2])
        for m in items:
            key = m[1] if unpack else group
            sources[m[1]] = key
            if m[1] in protected or page is None or (page in pages and not (ownership and unpack and _NUMBER.fullmatch(m[2]))):
                keep.add(key)
            if m[2].startswith("@"):
                refs.setdefault(key, set()).add(m[2][1:])
            elif manufacturing_signal(m[2]):
                keep.add(key)
                # Keep companion readings (e.g. thickness or quantity) in
                # specification tables. Single SFs are indivisible.
                if unpack and "<table" in line.lower():
                    keep.add(group)
        if page is not None and not items and not annotation:
            keep.add(group)
    for i, (_, items) in packed.items():
        if i in keep:
            keep.update(m[1] for m in items)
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
