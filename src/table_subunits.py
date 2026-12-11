"""Lossless row references and validated, one-level table partitions."""
from __future__ import annotations
import re
from typing import Any

def source_rows(content: str) -> list[dict[str, Any]]:
    matches = list(re.finditer('<tr\\b[^>]*>.*?</tr\\s*>', content, re.I | re.S))
    if not matches:
        matches = list(re.finditer('(?m)^\\s*\\|[^\\n]*(?:\\n|$)', content))
    if not matches:
        raise ValueError('No safely addressable HTML or Markdown rows')
    return [{'row_id': i, 'start': m.start(), 'end': m.end(), 'raw': m.group(0)} for i, m in enumerate(matches)]

def validate_plan(plan: dict, rows: list[dict], footnote_count: int) -> None:
    if not isinstance(plan.get('splittable'), bool):
        raise ValueError('splittable must be boolean')
    if not plan['splittable']:
        if not plan.get('reason'):
            raise ValueError('Unsplit tables require a reason')
        return
    headers = plan.get('header_row_ids')
    if not isinstance(headers, list) or not headers:
        raise ValueError('Shared headers must be identified')
    if any((type(i) is not int for i in headers)) or headers != list(range(len(headers))):
        raise ValueError('Header rows must be a contiguous original prefix')
    if len(headers) >= len(rows):
        raise ValueError('No body rows remain')
    groups = plan.get('groups')
    if not isinstance(groups, list) or not 2 <= len(groups) <= 5:
        raise ValueError('Use 2 to 5 row groups, or mark unsplittable')
    covered = []
    for group in groups:
        ids = group.get('row_ids')
        if not isinstance(ids, list) or not ids or any((type(i) is not int for i in ids)):
            raise ValueError('Each group needs integer source row IDs')
        if ids != list(range(ids[0], ids[-1] + 1)):
            raise ValueError('Each group must be contiguous and ordered')
        covered.extend(ids)
        notes = group.get('footnote_indices', [])
        if not isinstance(notes, list) or any((type(i) is not int or not 0 <= i < footnote_count for i in notes)):
            raise ValueError('Invalid footnote source indices')
    if covered != list(range(len(headers), len(rows))):
        raise ValueError('Body rows must be covered exactly once, in original order')

def dependency_rows(rows: list[dict], selected_ids: list[int]) -> list[int]:
    """Preserve preceding rows whose HTML rowspan intersects selected rows."""
    needed = set(selected_ids)
    changed = True
    while changed:
        changed = False
        for row in rows:
            start = row['row_id']
            spans = re.findall('\\browspan\\s*=\\s*[\\"\']?(\\d+)', row['raw'], re.I)
            if re.search('\\browspan\\s*=\\s*[\\"\']?0(?:[\\"\'\\s>])', row['raw'], re.I):
                length = len(rows) - start
            else:
                length = max([int(span) for span in spans] or [1])
            if start not in needed and any((start < i < start + length for i in needed)):
                needed.add(start)
                changed = True
    return sorted(needed - set(selected_ids))

def build_subunits(unit: dict, plan: dict) -> list[dict]:
    rows = source_rows(unit['content'])
    notes = unit.get('footnotes') or []
    validate_plan(plan, rows, len(notes))
    if not plan['splittable']:
        return []
    children = []
    for index, group in enumerate(plan['groups'], 1):
        ids = group['row_ids']
        headers = plan['header_row_ids']
        deps = dependency_rows(rows, headers + ids)
        fragments = [rows[i] for i in sorted(set(headers + deps + ids))]
        child = {'unit_id': f'{unit['unit_id']}_s{index:02d}', 'parent_unit_id': unit['unit_id'], 'page': unit['page'], 'page_idx': unit.get('page_idx'), 'type': 'table_subunit', 'content': ''.join((r['raw'] for r in fragments)), 'content_format': 'original_row_fragments_with_shared_context', 'header_row_ids': headers, 'body_row_ids': ids, 'dependency_row_ids': deps, 'source_fragments': fragments, 'footnotes': [notes[i] for i in group.get('footnote_indices', [])], 'footnote_indices': group.get('footnote_indices', []), 'captions': unit.get('captions') or [], 'bbox': None, 'parent_bbox': unit.get('bbox'), 'location_precision': 'parent_table_and_source_row_ids; no subregion bbox inferred', 'is_noise_candidate': False}
        assert all((unit['content'][r['start']:r['end']] == r['raw'] for r in fragments))
        children.append(child)
    return children
