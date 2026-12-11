from copy import deepcopy
import re
from src.table_column_coverage import literal_layout

def parsed_rows_and_candidates(content):
    layout = literal_layout(content)
    rows = []
    for rid, ids in layout['row_cells'].items():
        cells = [layout['cells'][cid] for cid in ids]
        description = next((c['text'] for c in cells if c['column_start'] == 0), '')
        occupied = list(dict.fromkeys((cid for cid in layout['row_occupancy'][rid] if cid)))
        values = [layout['cells'][cid]['text'] for cid in occupied if layout['cells'][cid]['column_start'] > 0 and layout['cells'][cid]['text']]
        rows.append(dict(row_id=rid, description=description, value_texts=values, explicit_cells=deepcopy(cells)))
    groups = []
    for index, row in enumerate(rows):
        if not index or not row['description'] or row['value_texts']:
            continue
        previous = rows[index - 1]
        text = row['description'].strip()
        prior = previous['description'].strip()
        if not prior or re.match('^(?:[•●▪*]|\\d+[.)]\\s)', text):
            continue
        chain = groups[-1]['parsed_row_ids'] if groups and groups[-1]['parsed_row_ids'][-1] == previous['row_id'] else [previous['row_id']]
        accumulated = ' '.join((rows[rid]['description'] for rid in chain))
        reasons = []
        if accumulated.count('(') > accumulated.count(')'):
            reasons.append('unclosed_parenthesis_in_previous_fragments')
        if re.match('^[a-z]', text):
            reasons.append('lowercase_continuation_with_empty_value')
        if re.search('\\b(?:and|of|for|with|via|the|by|to|per|including)\\s*$', prior, re.I):
            reasons.append('previous_description_ends_mid_phrase')
        if text.startswith('('):
            reasons.append('parenthetical_qualifier_on_separate_empty_value_row')
        if not reasons:
            continue
        if groups and groups[-1]['parsed_row_ids'][-1] == previous['row_id']:
            groups[-1]['parsed_row_ids'].append(row['row_id'])
            groups[-1]['hints'] = list(dict.fromkeys(groups[-1]['hints'] + reasons))
        else:
            groups.append(dict(parsed_row_ids=[previous['row_id'], row['row_id']], hints=reasons))
    return (rows, groups)

def validate_logical_rows(result, row_count):
    check = result.get('logical_row_integrity')
    if not isinstance(check, dict) or check.get('status') not in {'PASS', 'FAIL', 'UNCERTAIN'}:
        raise ValueError('Missing logical_row_integrity status')
    if not isinstance(check.get('groups'), list):
        raise ValueError('Logical row groups must be a list')
    for obj in [check] + check['groups']:
        if not isinstance(obj, dict) or obj.get('status') not in {'PASS', 'FAIL', 'UNCERTAIN'}:
            raise ValueError('Invalid logical row check')
        for key in ('source_observation', 'extracted_observation', 'reason'):
            if not isinstance(obj.get(key), str) or not obj[key].strip():
                raise ValueError('Missing logical row paired evidence')
    for group in check['groups']:
        ids = group.get('parsed_row_ids')
        if not isinstance(ids, list) or not ids or any((type(i) is not int or not 0 <= i < row_count for i in ids)):
            raise ValueError('Invalid parsed row references')
        flag = group.get('parsing_preserves_source_relationship')
        if flag is not None and type(flag) is not bool:
            raise ValueError('Invalid relationship verdict')
        single = group.get('source_single_logical_record')
        if single is not None and type(single) is not bool:
            raise ValueError('Invalid source logical record verdict')

def enforce_logical_row_gate(raw, candidates):
    result = deepcopy(raw)
    check = result.get('logical_row_integrity') or {}
    blocked = []
    groups = check.get('groups') or []
    if check.get('status') != 'PASS':
        blocked.append('logical_row_integrity')
    for i, group in enumerate(groups):
        if group.get('status') != 'PASS' or group.get('parsing_preserves_source_relationship') is not True:
            blocked.append('group:' + str(i))
        if group.get('source_single_logical_record') is None:
            blocked.append('uncertain_source_group:' + str(i))
        elif group['source_single_logical_record'] is True and len(set(group.get('parsed_row_ids', []))) > 1:
            blocked.append('split_source_record:' + str(i))
    for i, candidate in enumerate(candidates):
        required = set(candidate['parsed_row_ids'])
        if not any((required <= set(group.get('parsed_row_ids', [])) for group in groups)):
            blocked.append('unreviewed_candidate:' + str(i))
    if not result.get('assessable'):
        blocked.append('unassessable')
    result['model_scores'] = {k: raw.get(k) for k in ('body_score', 'overall_score')}
    for field in ('body_score', 'overall_score'):
        if not result.get('assessable'):
            result[field] = None
        elif blocked:
            result[field] = min(result[field], 0.69)
    result['logical_row_gate'] = dict(version='logical_row_integrity_v1', passed=not blocked, blocked_by=blocked, cap=0.69)
    return result
