from copy import deepcopy
import json
from src.visual_client import parse_result
CHECKS = ('block_boundary', 'row_titles', 'column_titles', 'merged_cells', 'values_and_units', 'footnotes', 'self_contained_scope')

def validate_judgment(result, check_names=CHECKS):
    parse_result(json.dumps(result))
    checks = result.get('checks')
    if not isinstance(checks, dict) or set(checks) != set(check_names):
        raise ValueError(f'All {len(check_names)} acceptance checks are required')
    for name in check_names:
        item = checks[name]
        if not isinstance(item, dict) or item.get('status') not in {'PASS', 'FAIL', 'UNCERTAIN'}:
            raise ValueError(f'Invalid check status: {name}')
        for key in ('source_observation', 'extracted_observation', 'reason'):
            if not isinstance(item.get(key), str) or not item[key].strip():
                raise ValueError(f'Missing {name}/{key}')
    if not isinstance(result.get('limitations'), list):
        raise ValueError('limitations must be a list')

def enforce_gate(raw, check_names=CHECKS, version='all_checks_pass_v1'):
    """Never raise a score; missing/malformed checks also fail closed."""
    result = deepcopy(raw)
    blocked = []
    for name in check_names:
        item = (result.get('checks') or {}).get(name)
        if not isinstance(item, dict) or item.get('status') != 'PASS' or any((not isinstance(item.get(k), str) or not item[k].strip() for k in ('source_observation', 'extracted_observation', 'reason'))):
            blocked.append(name)
    if any((e.get('severity') in {'major', 'critical'} for e in result.get('errors', []))):
        blocked.append('material_error')
    if result.get('limitations'):
        blocked.append('unresolved_limitations')
    if not result.get('assessable'):
        blocked.append('unassessable')
    result['model_scores'] = {k: raw.get(k) for k in ('body_score', 'overall_score')}
    for field in ('body_score', 'overall_score'):
        if not result.get('assessable'):
            result[field] = None
        elif blocked:
            result[field] = min(result[field], 0.69)
    result['acceptance_gate'] = {'version': version, 'passed': not blocked, 'blocked_by': blocked, 'score_cap_if_blocked': 0.69}
    return result
ROW_SCOPE_EXTRA_CHECKS = ('empty_cell_authenticity', 'full_column_coverage', 'text_position_vs_scope', 'background_defined_boundaries')
ROW_SCOPE_CHECKS = CHECKS + ROW_SCOPE_EXTRA_CHECKS

def validate_row_scope_judgment(result):
    validate_judgment(result, ROW_SCOPE_CHECKS)

def enforce_row_scope_gate(result):
    return enforce_gate(result, ROW_SCOPE_CHECKS, 'seven_plus_row_scope11_v1')
