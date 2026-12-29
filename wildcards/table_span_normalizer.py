"""#7 Multi-layer HTML/table span normalizer (stdlib-only, no HTML deps)."""
from __future__ import annotations
from html.parser import HTMLParser
from typing import Any, Dict, List


class _TableParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tables=[]; self._cur=None; self._row=None; self._cell=None; self._cell_attrs={}
    def handle_starttag(self, tag, attrs):
        a=dict(attrs)
        if tag=='table': self._cur=[]
        elif tag=='tr' and self._cur is not None: self._row=[]
        elif tag in ('td','th') and self._row is not None:
            self._cell=[]; self._cell_attrs={'colspan':int(a.get('colspan','1') or 1),'rowspan':int(a.get('rowspan','1') or 1)}
    def handle_data(self, data):
        if self._cell is not None: self._cell.append(data)
    def handle_endtag(self, tag):
        if tag in ('td','th') and self._row is not None:
            text=' '.join(''.join(self._cell or []).split())
            self._row.append({'text':text, **self._cell_attrs}); self._cell=None
        elif tag=='tr' and self._cur is not None and self._row is not None:
            self._cur.append(self._row); self._row=None
        elif tag=='table' and self._cur is not None:
            self.tables.append(self._cur); self._cur=None


def normalize_html_tables(html: str, *, max_cells: int = 20000) -> Dict[str, Any]:
    p=_TableParser(); p.feed(html or ""); p.close()
    out=[]
    for t in p.tables:
        grid=[]; occupancy={}
        for r_idx,row in enumerate(t):
            while len(grid) <= r_idx: grid.append([])
            c=0
            for cell in row:
                while (r_idx,c) in occupancy: c+=1
                rowspan=max(1, min(int(cell.get('rowspan',1)), 100))
                colspan=max(1, min(int(cell.get('colspan',1)), 100))
                for dr in range(rowspan):
                    for dc in range(colspan):
                        rr=r_idx+dr; cc=c+dc
                        while len(grid) <= rr: grid.append([])
                        while len(grid[rr]) <= cc: grid[rr].append('')
                        if rr==r_idx:
                            grid[rr][cc]=cell.get('text','')
                        elif dc==0:
                            grid[rr][cc]=cell.get('text','')
                        occupancy[(rr,cc)]=True
                c += colspan
                if sum(len(r) for r in grid) > max_cells:
                    raise ValueError('table too large')
        width=max((len(r) for r in grid), default=0)
        for r in grid:
            while len(r) < width: r.append('')
        out.append({'rows':grid,'row_count':len(grid),'col_count':width})
    return {'tables':out,'table_count':len(out)}
