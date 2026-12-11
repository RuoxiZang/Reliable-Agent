# Copyright (c) Opendatalab. All rights reserved.
from __future__ import annotations
import json
import re
from collections import Counter
from pathlib import Path
from time import perf_counter
from typing import Any

def clean_text(text: str) -> str:
    """
    对文本做最保守的标准化。

    注意：
    我们不修改实际语义，只处理明显多余的空白。
    """
    text = text.replace('\r\n', '\n')
    text = text.replace('\r', '\n')
    text = re.sub('\\n{3,}', '\n\n', text)
    return text.strip()

def extract_text(obj: Any) -> str:
    """
    尽量从 MinerU structured content 的任意结构中提取
    一个可读文本表示。

    这里故意写得比较宽松，因为不同 block 类型的 content
    结构可能不同。

    原始结构并不会丢失：
    structured_content.json 仍然会完整保存。
    """
    if obj is None:
        return ''
    if isinstance(obj, str):
        return clean_text(obj)
    if isinstance(obj, (int, float, bool)):
        return str(obj)
    if isinstance(obj, list):
        parts = []
        for item in obj:
            value = extract_text(item)
            if value:
                parts.append(value)
        return clean_text('\n'.join(parts))
    if isinstance(obj, dict):
        if 'content' in obj:
            value = extract_text(obj['content'])
            if value:
                return value
        for key in ('text', 'html', 'latex', 'caption', 'title'):
            if key in obj:
                value = extract_text(obj[key])
                if value:
                    return value
        parts = []
        for key, value in obj.items():
            if key in {'bbox', 'index', 'page_idx', 'type', 'id'}:
                continue
            text = extract_text(value)
            if text:
                parts.append(text)
        return clean_text('\n'.join(parts))
    return ''

def build_units(structured_content: dict[str, Any]) -> list[dict[str, Any]]:
    """
    把 MinerU structured_content 转成第一版 units。

    Day 1 暂时采用 block-level unit。

    page:
        使用人类习惯的 1-based 页码

    page_idx:
        保留 MinerU 原始 0-based 页码

    unit_id:
        p006_b0012
        表示 PDF 第 6 页、第 12 个 block
    """
    units = []
    pages = structured_content.get('pages', [])
    for page_position, page in enumerate(pages):
        page_idx = page.get('page_idx', page_position)
        page_number = int(page_idx) + 1
        blocks = page.get('blocks', [])
        for block_position, block in enumerate(blocks):
            if not isinstance(block, dict):
                continue
            block_type = block.get('type', 'unknown')
            content = extract_text(block)
            if not content:
                continue
            unit_id = f'p{page_number:03d}_b{block_position:04d}'
            is_noise_candidate = block_type in {'page_header', 'page_footer', 'footer', 'page_number'}
            unit = {'unit_id': unit_id, 'page': page_number, 'page_idx': page_idx, 'block_index': block_position, 'type': block_type, 'content': content, 'bbox': block.get('bbox'), 'captions': block.get('captions', []), 'footnotes': block.get('footnotes', []), 'image_source': block.get('image_source'), 'is_noise_candidate': is_noise_candidate, 'char_count': len(content)}
            units.append(unit)
    return units

def validate_units(units: list[dict[str, Any]]) -> None:
    """
    打印 Day 1 sanity check 信息。
    """
    if not units:
        raise RuntimeError('没有生成任何 unit，请检查 structured_content。')
    print()
    print('=' * 80)
    print('Units sanity check')
    print('=' * 80)
    print(f'总 unit 数：{len(units)}')
    bbox_count = sum((1 for unit in units if unit.get('bbox') is not None))
    table_units = [unit for unit in units if unit['type'] == 'table']
    table_with_footnotes_count = sum((1 for unit in table_units if unit.get('footnotes')))
    noise_candidate_count = sum((1 for unit in units if unit.get('is_noise_candidate')))
    print(f'有 bbox 的 units：{bbox_count}')
    print(f'table units：{len(table_units)}')
    print(f'带 footnotes 的 table units：{table_with_footnotes_count}')
    print(f'noise candidates：{noise_candidate_count}')
    page_count = len({unit['page'] for unit in units})
    print(f'包含内容的页数：{page_count}')
    type_counter = Counter((unit['type'] for unit in units))
    print()
    print('Unit 类型分布：')
    for unit_type, count in type_counter.most_common():
        print(f'  {unit_type}: {count}')
    print()
    print('前 10 个 units：')
    for unit in units[:10]:
        preview = unit['content']
        preview = preview.replace('\n', ' ')
        if len(preview) > 120:
            preview = preview[:120] + '...'
        print(f'[{unit['unit_id']}] page={unit['page']} type={unit['type']} {preview}')
    if table_units:
        table_unit = table_units[0]
        table_preview = table_unit['content'].replace('\n', ' ')
        if len(table_preview) > 300:
            table_preview = table_preview[:300] + '...'
        print()
        print('第一个 table unit：')
        print(f'  unit_id: {table_unit['unit_id']}')
        print(f'  page: {table_unit['page']}')
        print(f'  bbox: {table_unit.get('bbox')}')
        print(f'  captions: {table_unit.get('captions')}')
        print(f'  footnotes: {table_unit.get('footnotes')}')
        print(f'  image_source: {table_unit.get('image_source')}')
        print(f'  content preview: {table_preview}')
