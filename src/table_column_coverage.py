"""Literal column occupancy for visual inspection; never edit content or units."""
from copy import deepcopy
from html.parser import HTMLParser
import re
from src.table_subunits import source_rows

class _Cells(HTMLParser):

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.cells = []
        self.current = None

    def handle_starttag(self, tag, attrs):
        if tag in {'td', 'th'}:
            if self.current is not None:
                raise ValueError('Nested table cells are not supported by the inspection view')
            attrs = dict(attrs)
            self.current = dict(text='', colspan=int(attrs.get('colspan', 1)), rowspan=int(attrs.get('rowspan', 1)))
        elif tag == 'br' and self.current is not None:
            self.current['text'] += '\n'

    def handle_data(self, data):
        if self.current is not None:
            self.current['text'] += data

    def handle_endtag(self, tag):
        if tag in {'td', 'th'} and self.current is not None:
            self.cells.append(self.current)
            self.current = None

def literal_layout(content):
    rows = source_rows(content)
    grid = {}
    cells = {}
    row_cells = {}
    warnings = []
    for row in rows:
        rid = row['row_id']
        if re.search('<t[dh]\\b', row['raw'], re.I):
            parser = _Cells()
            parser.feed(row['raw'])
            if parser.current is not None:
                raise ValueError('Unclosed cell in inspection input')
            parsed = parser.cells
        else:
            values = re.split('(?<!\\\\)\\|', row['raw'].strip().removeprefix('|').removesuffix('|'))
            parsed = [dict(text=v.strip(), colspan=1, rowspan=1) for v in values]
        col = 0
        ids = []
        for index, cell in enumerate(parsed):
            while (rid, col) in grid:
                col += 1
            width = cell['colspan']
            height = len(rows) - rid if cell['rowspan'] == 0 else cell['rowspan']
            if not 1 <= width <= 1000 or not 1 <= height <= 1000:
                raise ValueError('Invalid or excessive cell span')
            cid = f'r{rid}_c{index}'
            item = dict(cell_id=cid, origin_row_id=rid, text=cell['text'].strip(), column_start=col, column_end=col + width - 1, row_end=rid + height - 1, colspan=width, rowspan=height, is_explicit_blank=not cell['text'].strip())
            cells[cid] = item
            ids.append(cid)
            if rid + height > len(rows):
                warnings.append(f'{cid}: rowspan extends beyond parsed table')
            for r in range(rid, min(rid + height, len(rows))):
                for c in range(col, col + width):
                    if (r, c) in grid:
                        raise ValueError('Overlapping parsed spans in inspection input')
                    grid[r, c] = cid
            col += width
        row_cells[rid] = ids
    count = max((c + 1 for _, c in grid), default=0)
    return dict(column_count=count, cells=cells, row_cells=row_cells, row_occupancy={r['row_id']: [grid.get((r['row_id'], c)) for c in range(count)] for r in rows}, warnings=warnings)

def coverage_for_child(layout, child):

    def view(rid):
        occupied = layout['row_occupancy'][rid]
        ids = list(dict.fromkeys((cid for cid in occupied if cid is not None)))
        cells = [deepcopy(layout['cells'][cid]) for cid in ids]
        return dict(row_id=rid, column_occupancy=occupied, cells=cells, readable_coverage=[f'{c['cell_id']}: columns {c['column_start']}..{c['column_end']}; ' + ('EXPLICIT EMPTY CELL' if c['is_explicit_blank'] else c['text']) for c in cells])
    return dict(index_base=0, column_count=layout['column_count'], scope='Literal extraction only, including description/item column; not verified source structure. Occupancy null means no parsed footprint, not an explicit empty cell.', header_rows=[view(r) for r in child['header_row_ids']], dependency_rows=[view(r) for r in child['dependency_row_ids']], target_rows=[view(r) for r in child['body_row_ids']], warnings=deepcopy(layout['warnings']))
