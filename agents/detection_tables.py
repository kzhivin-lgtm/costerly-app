"""Keep the logical cell independent from the proven word position and table extent."""
from collections import defaultdict
from html.parser import HTMLParser
from agents.detection_page_fusion import center, inside, valid, same, rectangle


class Cells(HTMLParser):
    def __init__(self):
        super().__init__()
        self.cells, self.until = [], {}
        self.row, self.cell = 0, None

    def handle_starttag(self,tag,attrs):
        if tag=="tr":
            self.row += 1
            self.column = 1
        elif tag in ("td","th") and self.row:
            attrs = dict(attrs)
            def span(key):
                try:
                    return max(1,int(attrs.get(key,1)))
                except (TypeError,ValueError):
                    return 1
            while self.column in self.until and self.until[self.column] >= self.row:
                self.column += 1
            row_span,column_span = span('rowspan'),span('colspan')
            self.cell = dict(row=self.row, column=self.column, text="", rowspan=row_span,
                             colspan=column_span, bbox=None, cell_bbox=None, support=[])
            if row_span>1:
                # HTML limits colspan to 1000. Avoid iterating arbitrary model-provided counts.
                if column_span>1000:
                    self.cell["ambiguous_span"] = True
                else:
                    for col in range(self.column,self.column+column_span):
                        self.until[col] = self.row+row_span-1
            self.column += column_span
            self.cells.append(self.cell)
        elif tag=="br" and self.cell is not None:
            self.cell["text"] += "\n"

    def handle_data(self,data):
        if self.cell is not None:
            self.cell["text"] += data

    def handle_endtag(self,tag):
        if tag in ("td","th","tr"):
            self.cell = None


def _grid(page,box,evidence):
    """Use full spanning rules only. Never assume equal column or row widths."""
    x,y,u,v = box
    xx, yy = set(), set()
    for line in evidence.get('vector_line_segments',()):
        if line['page_number']!=page:
            continue
        a,b = line['start'],line['end']
        l,r = sorted((a['x'],b['x']))
        t,d = sorted((a['y'],b['y']))
        if l<=x+3 and r>=u-3 and y-3<=t<=v+3 and d-t<=2:
            yy.add(round(t))
        if t<=y+3 and d>=v-3 and x-3<=l<=u+3 and r-l<=2:
            xx.add(round(l))
    return sorted(xx),sorted(yy)


def table_cells(page, comparison, evidence, rapid):
    if not page:
        return []
    number = page["page_number"]
    blocks = [b for b in page.get("blocks",()) if b.get("type")=="table"]
    tables = list(page.get("tables",()))
    for block in blocks:
        if not any(t.get("content")==block.get("content") or
                   (t.get("id") and t.get("id")==block.get("table_id")) for t in tables):
            tables.append(block)
    cells = []
    for i,table in enumerate(tables):
        parsed = Cells()
        from agents.detection_observations import screen
        working = dict(table)
        screen([working],field="content")
        parsed.feed(working.get("content") or "")
        parsed.close()
        matches = [b for b in blocks if (table.get("id") and table.get("id")==b.get("table_id"))
                   or table.get("content")==b.get("content")]
        box = valid(table) or (valid(matches[0]) if len(matches)==1 else None)
        by_text = defaultdict(list)
        for cell in parsed.cells:
            cell.update(table=table.get("id") or f"p{number}:table{i}",page_number=number,
                        table_bbox=rectangle(box) if box else None)
            cells.append(cell)
            if cell["text"].strip():
                by_text["".join(cell["text"].split())].append(cell)
        if not box or not parsed.cells:
            continue
        xs,ys = _grid(number,box,evidence)
        if (len(xs)==max(c['column']+c['colspan'] for c in parsed.cells) and
                len(ys)==max(c['row']+c['rowspan'] for c in parsed.cells)):
            for c in parsed.cells:
                j,k = c['column']-1,c['row']-1
                c['cell_bbox'] = rectangle((xs[j],ys[k],xs[j+c['colspan']],ys[k+c['rowspan']]))
        positions = defaultdict(list)
        for row in [*evidence.get("text_blocks",()),*comparison.get('google',()),*rapid]:
            if row.get("page_number")!=number or row.get("source")=="mistral_ocr":
                continue
            pos = valid(row.get("source_bbox") or row.get("bbox"))
            key = "".join(row.get("text","").split())
            if not pos or key not in by_text or not inside(center(pos),box):
                continue
            found = [s for s in positions[key] if same(s[0],pos)]
            if not found:
                positions[key].append((pos,[row['reading_id']]))
            elif len(found)==1:
                found[0][1].append(row['reading_id'])
        for key, items in by_text.items():
            locs = positions[key]
            # A word in "600 x 720" cannot fill a separate 600 cell. Prefer full
            # measurements with independent support before considering fragments.
            full = [(valid(m["bbox"]),m["support"]) for m in comparison.get("marks",())
                    if m.get("bbox") and "".join(m["text"].split())==key
                    and inside(center(valid(m["bbox"])),box) and len(m["support"])>=2]
            if len(full)==len(items):
                locs = full
            elif len(locs)>len(items):
                # Anchor the row to a unique, located sibling, never to its index alone.
                siblings = [v[0] for k,v in positions.items() if len(v)==1 and len(by_text[k])==1
                            and by_text[k][0]["row"]==items[0]["row"]]
                if siblings and len({c["row"] for c in items})==1:
                    locs = [(b,refs) for b,refs in locs if all(
                        min(box2[3],b[3])>max(box2[1],b[1]) for box2,_ in siblings)]
            if len(locs)!=len(items):
                continue
            if len(items)>1:
                if all(c['cell_bbox'] for c in items):
                    choices = [[p for p in locs if inside(center(p[0]),valid(c['cell_bbox']))] for c in items]
                    if any(len(z)!=1 for z in choices) or len({z[0][0] for z in choices})!=len(items):
                        continue
                    locs = [z[0] for z in choices]
                elif (len({c['row'] for c in items})==1 and
                      max(p[0][1] for p in locs)<min(p[0][3] for p in locs)):
                    locs = sorted(locs,key=lambda p:p[0][0])
                    if any(a[0][2]>=b[0][0] for a,b in zip(locs,locs[1:])):
                        continue
                else:
                    continue
            for c,(pos,refs) in zip(items,locs):
                if c['cell_bbox'] and not inside(center(pos),valid(c['cell_bbox'])):
                    continue
                c.update(bbox=rectangle(pos), support=refs)
    return cells
