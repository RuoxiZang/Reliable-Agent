from copy import deepcopy
import re
from src.table_quality_gate import ROW_SCOPE_CHECKS, enforce_row_scope_gate, validate_row_scope_judgment
_RENAMES = {'source_fragments': 'parsed_fragments', 'full_parent_content': 'parsed_parent_content'}
_PATTERNS = (('parsed_field_reference', re.compile('\\b(?:full_parent_content|parsed_parent_content|source_fragments|parsed_fragments|parsed_column_coverage)\\b', re.I)), ('html_reference', re.compile('\\bhtml\\b', re.I)), ('html_tag', re.compile('</?\\s*(?:table|tr|td|th)\\b', re.I)), ('html_span_attribute', re.compile('\\b(?:colspan|rowspan)\\s*=\\s*[\\"\\\']?\\d+', re.I)))

def parsed_payload_view(value):
    """Rename keys in a copy for the LLM only, never alter document strings."""
    if isinstance(value, dict):
        result = {_RENAMES.get(k, k): parsed_payload_view(v) for k, v in value.items()}
        if result.get('content_format') == 'original_row_fragments_with_shared_context':
            result['content_format'] = 'parsed_row_fragments_with_shared_context'
        return result
    if isinstance(value, list):
        return [parsed_payload_view(v) for v in value]
    return deepcopy(value)

def lexical_source_violations(judge):
    """Can also screen old responses without asserting new schema compliance."""
    findings = []
    for name, item in (judge.get('checks') or {}).items():
        if not isinstance(item, dict):
            continue
        evidence = item.get('source_evidence')
        fields = {'source_observation': item.get('source_observation')}
        if isinstance(evidence, dict):
            fields['visible_evidence'] = evidence.get('visible_evidence')
        for field, text in fields.items():
            if not isinstance(text, str):
                continue
            for rule, pattern in _PATTERNS:
                found = pattern.search(text)
                if found:
                    findings.append(dict(check=name, field=field, rule=rule, match=found.group(0), observation=text))
    return findings

def validate_source_guard_judgment(result):
    validate_row_scope_judgment(result)

def enforce_source_guard(raw):
    result = enforce_row_scope_gate(raw)
    findings = lexical_source_violations(raw)
    per_check = {name: [] for name in ROW_SCOPE_CHECKS}
    for finding in findings:
        if finding['check'] in per_check:
            per_check[finding['check']].append(finding['rule'])
    for name in ROW_SCOPE_CHECKS:
        item = (raw.get('checks') or {}).get(name, {})
        evidence = item.get('source_evidence') if isinstance(item, dict) else None
        if not isinstance(evidence, dict):
            per_check[name].append('missing_source_evidence')
        else:
            indices = evidence.get('image_indices')
            if evidence.get('origin') != 'pdf_image':
                per_check[name].append('invalid_origin')
            if not isinstance(indices, list) or not indices or any((type(i) is not int or i not in {1, 2} for i in indices)):
                per_check[name].append('invalid_image_reference')
            if not isinstance(evidence.get('visible_evidence'), str) or not evidence['visible_evidence'].strip():
                per_check[name].append('missing_visible_evidence')
        issues = list(dict.fromkeys(per_check[name]))
        if name in result.get('checks', {}):
            check = result['checks'][name]
            check['model_status'] = check.get('status')
            check['source_verification'] = dict(valid=not issues, violations=issues)
            if issues and check.get('status') == 'PASS':
                check['status'] = 'UNCERTAIN'
        if issues:
            result['acceptance_gate']['blocked_by'].append('source_origin:' + name)
    blocked = any(per_check.values())
    if blocked:
        result['acceptance_gate']['passed'] = False
        for field in ('body_score', 'overall_score'):
            if result.get('assessable'):
                result[field] = min(result[field], 0.69)
    result['acceptance_gate']['version'] = 'row_scope11_source_origin_v1'
    result['source_origin_guard'] = dict(passed=not blocked, lexical_findings=findings, scope='Declared origin and prohibited textual citations only; does not establish visual truth.')
    return result
