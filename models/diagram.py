"""Small dependency-free SVG diagrams built from automata transition data."""
from html import escape

def automaton_svg(states, edges, start, accepting=(), width=900):
    states=list(states); accepting=set(accepting); gap=width/max(1,len(states)); y=115
    chunks=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="260" viewBox="0 0 {width} 260"><defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="3" orient="auto"><path d="M0,0 L0,6 L8,3 z" fill="#586579"/></marker></defs><rect width="100%" height="100%" rx="16" fill="#fff"/>']
    pos={s:(gap*(i+.5),y) for i,s in enumerate(states)}
    for src,dst,label in edges:
        if src not in pos or dst not in pos: continue
        x1,y1=pos[src];x2,y2=pos[dst]
        if src==dst: chunks.append(f'<path d="M{x1-22},{y1-20} C{x1-55},{y1-85} {x1+55},{y1-85} {x1+22},{y1-20}" fill="none" stroke="#586579" marker-end="url(#a)"/>')
        else: chunks.append(f'<path d="M{x1+24},{y1} L{x2-25},{y2}" stroke="#586579" marker-end="url(#a)"/>')
        chunks.append(f'<text x="{(x1+x2)/2}" y="{y1-13}" text-anchor="middle" font-size="12" fill="#344054">{escape(str(label))}</text>')
    for s,(x,y) in pos.items():
        chunks.append(f'<circle cx="{x}" cy="{y}" r="23" fill="#eef2ff" stroke="#6658c8" stroke-width="2"/>')
        if s in accepting: chunks.append(f'<circle cx="{x}" cy="{y}" r="19" fill="none" stroke="#6658c8"/>')
        chunks.append(f'<text x="{x}" y="{y+5}" text-anchor="middle" font-size="12">{escape(str(s))}</text>')
    if start in pos:
        x,y=pos[start];chunks.append(f'<path d="M{x-58},{y} L{x-27},{y}" stroke="#14a39a" marker-end="url(#a)"/><text x="{x-60}" y="{y-8}" text-anchor="end" font-size="11">start</text>')
    return ''.join(chunks)+'</svg>'
