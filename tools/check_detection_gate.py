"""Compare Detection code and contracts with the approved, versioned block map.

No network access, runtime imports, snapshot writes or credentials. The initial
13 manifest is reviewed against 11.21. Later changes require a new revision and
approval record relative to the previous staging manifest, including removals.
"""
import argparse
import ast
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MAP = 'notes/detection_13_blocks.json'


@lru_cache
def source(path):
    return (ROOT / path).read_text(encoding='utf-8')


def component(spec):
    path, _, symbol = spec.partition('#')
    text = source(path)
    if not symbol:
        return text
    node, = [n for n in ast.parse(text).body if getattr(n, 'name', None)==symbol]
    return ast.get_source_segment(text, node)


def fingerprint(block, read=component):
    content = [(name,read(name)) for name in block["components"]]
    return sha256(json.dumps([content,block["consumers"]],ensure_ascii=False).encode()).hexdigest()


def verify(current, previous=None, read=component):
    errors = []
    blocks = current['blocks']
    if current.get('detection')!='13.1' or current.get('count')!=len(blocks) or not blocks:
        errors.append('Inventory mismatch')
    prior = (previous or {}).get('blocks',{})
    for key, block in blocks.items():
        if not block.get('components') or not set(block['consumers']) <= blocks.keys():
            errors.append(f'{key} missing component or consumer')
        if not re.fullmatch(r'[1-9][0-9]*[.][0-9]+',block['revision']):
            errors.append(f'{key} invalid revision')
        actual = fingerprint(block,read)
        if actual!=block['sha256']:
            errors.append(f'{key} content or wiring changed at {block["revision"]}')
        old = prior.get(key)
        if old and old != block:
            before, after = (tuple(map(int,z['revision'].split('.'))) for z in (old,block))
            if after <= before or old['note']==block['note'] or old['approval']==block['approval']:
                errors.append(f'{key} new revision, note and approval required')
        if not block.get('approval','').strip() or not block.get('note','').strip():
            errors.append(f'{key} approval and note required')
        if key not in prior and key in (previous or {}).get('removed',{}):
            errors.append(f'{key} cannot reuse a retired block')
    if previous:
        for key in prior.keys()-blocks.keys():
            retire = current.get('removed',{}).get(key,{})
            if not (retire.get('approval') and retire.get('note') and
                    retire.get('previous_sha256') == prior[key]['sha256']):
                errors.append(f'{key} unapproved deletion')
        for key,entry in previous.get('removed',{}).items():
            if current.get('removed',{}).get(key)!=entry:
                errors.append(f'{key} retirement history changed')
    return errors


def git_map(base):
    # The approved first baseline predates the block map.
    if not re.fullmatch('[a-f0-9]{40}',base):
        raise ValueError('Expected a full base SHA')
    result = subprocess.run(['git','show',f'{base}:{MAP}'],cwd=ROOT,capture_output=True,text=True)
    if result.returncode:
        if base != 'adb5393105c4c0e32ccf571819131b633d84b4e5':
            raise ValueError('Previous approved map unavailable')
        return None
    return json.loads(result.stdout)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--base')
    args=parser.parse_args()
    current=json.loads(source(MAP))
    previous=git_map(args.base) if args.base else None
    errors=verify(current,previous)
    if not previous and set(current['blocks']) != {f'{s}.{n}' for s,count in ((1,5),(2,9)) for n in range(1,count+1)}:
        errors.append('Initial Detection 13 inventory must contain the approved 14 blocks')
    if errors:
        print(*errors,sep='\n',file=sys.stderr)
        return 1
    print(f"Detection Gate: {current['count']} blocks verified")
    return 0


if __name__ == '__main__':
    sys.exit(main())
