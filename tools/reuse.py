"""Build the offline source browser from two readable snapshots and measured entries."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

import sharing
from trials import require, TASKS

LABELS = ('Bowls', 'Push T', 'Pack', 'Fold', 'Mugs', 'Sweep', 'Pour', 'Toast',
          'Number', 'Dolls', 'Laptop', 'Blocks')


def describe(version, source, record):
    """Verify byte accounting against the actual lines before displaying them."""
    require(record['policy_sha256'] == sha256(source).hexdigest()
            and record['policy_bytes'] == len(source), 'source mismatch')
    spans = list(sharing.definitions(source, compile(source, version, 'exec')))
    keys = sorted(spans, key=lambda pair: pair[0].co_firstlineno)
    records = record['functions']
    names = list(TASKS.values())
    hits = {id(f): set(item['tasks']) for (f, _), item in zip(keys, records, strict=True)}
    require(all(group <= set(names) for group in hits.values()), 'unknown task')
    summary = sharing.summarize(spans, hits, len(source))
    require(all(record[k] == v for k, v in summary.items()), 'source accounting mismatch')
    functions = []
    lines = source.splitlines(keepends=True)
    for row in records:
        start = row['line'] - 1
        code = b''.join(lines[start:])[:row['bytes']]
        functions.append(dict(name=row['name'], line=start+1, bytes=len(code),
                              tasks=sorted(names.index(k) for k in row['tasks']),
                              source=code.decode().rstrip()))
    return dict(label=version.title(), bytes=len(source), groups=summary['groups'],
                module=summary['module_bytes'], functions=functions)


def render(root):
    pair = json.loads((root/'docs/sharing.json').read_bytes())
    a, b = pair
    require(a['command_sha256'] == b['command_sha256'] and
            a['corpus_sha256'] == b['corpus_sha256'] and a['per_task'] == b['per_task'],
            'incomparable recordings')
    require(set(a['per_task']) == set(TASKS.values()), 'missing task')
    for r in pair:
        for key in ('calls', 'total', 'frames', 'complete', 'rows'):
            require(r[key] == sum(t[key] for t in r['per_task'].values()), 'bad totals')
    stages = [describe(v, (root/'reference'/f'{v}.py').read_bytes(), r)
              for v, r in zip(('expanded', 'consolidated'), pair, strict=True)]
    data = dict(stages=stages, tasks=list(TASKS.values()), labels=LABELS)
    payload = json.dumps(data, ensure_ascii=True, separators=(',', ':')).replace('<', r'\u003c')
    return (PAGE.replace('@style@', STYLE).replace('@script@', SCRIPT)
            .replace('@recordings@', f"{a['total']:,}").replace('@complete@', f"{a['complete']:,}")
            .replace('@calls@', f"{a['calls']:,}").replace('@rows@', f"{a['rows']:,}")
            .replace('@data@', payload))


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Shared routines · RoboDojo Gen12</title><style>@style@</style></head>
<body><main>
<header><strong>RoboDojo Gen12</strong><span>Source audit &nbsp; / &nbsp; Clean seed 0</span></header>
<div class="headline">
 <h1>Which routines do tasks share?</h1>
 <div class="switch"><button id="expanded">Expanded</button><button id="consolidated">Consolidated</button></div>
</div>
<p class="intro">We replayed @recordings@ recordings through each readable program. A dot means at least one
call entered that routine during the task. Open any row to read its Python source.</p>
<section class="overview" aria-label="Source accounting">
 <div class="summary">
   <div class="cap">Raw Python source</div><div id="size"></div>
   <div id="composition" aria-hidden="true"></div>
   <div id="legend"></div>
 </div>
 <div class="allocation">
   <div class="cap">Bytes in routines observed on only one task</div>
   <div id="bars"></div>
   <div id="focus"></div>
 </div>
</section>
<div class="filters">
 <label>Show<select id="scope"><option value="shared">Multiple tasks</option>
 <option value="single">One task</option><option value="unseen">No observed entry</option>
 <option value="all">All routines</option></select></label>
 <label>Used by<select id="task"><option value="">All tasks</option></select></label>
 <label>Find a routine<input id="search" type="search" placeholder="e.g. circle" autocomplete="off"></label>
 <button id="clear">Reset</button><span id="count" aria-live="polite"></span>
</div>
<div class="window" tabindex="0" role="region" aria-label="Function use by task">
 <div class="sheet"><div class="column matrix"><span>Routine</span><span>Bytes</span></div>
 <div id="matrix"></div></div>
</div>
<noscript>Enable local JavaScript to view the source and measured task usage.</noscript>
<footer>
 <h2>What this measures</h2>
 <p>The two programs produced identical command bytes over @calls@ compared calls and @rows@ command rows.
 Only @complete@ recordings ended on the same call as both policies. The remaining observations cover prefixes.</p>
 <p>Each definition counts once, from its first line through the end of its body, including any nested routines.
 Module text includes imports and gaps between definitions. A call can skip branches. A missing dot means
 we saw no entry on these recordings. Neither condition says whether a task succeeded.</p>
</footer></main>
<script type="application/json" id="data">@data@</script><script>@script@</script>
</body></html>"""

STYLE = """
:root{--ink:#142c32;--muted:#4f6569;--sea:#007763;--pale:#bcdfd5;--edge:#d9ded9;--paper:#faf9f4;
 --red:#b26041;--mono:ui-monospace,Consolas,monospace}
*{box-sizing:border-box}
body{background:var(--paper);color:var(--ink);font:15px/1.5 system-ui,sans-serif;margin:0;font-variant-numeric:tabular-nums}
main{max-width:1240px;padding:28px clamp(16px,4vw,52px) 48px;margin:auto}
header,.headline,.filters,.entries,.legend{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header,.headline,.legend{justify-content:space-between}
header,.cap{font:600 12px/1.5 var(--mono);text-transform:uppercase;letter-spacing:.08em}
header{padding-bottom:13px;border-bottom:1px solid var(--ink)}
header span,.cap{color:var(--sea)}
strong:before{content:"";display:inline-block;margin-right:10px;height:16px;width:16px;border:5px solid var(--sea);
 border-radius:50%;vertical-align:middle}
.headline{margin-top:29px}
h1,h2,#size{font-weight:400;font-family:Georgia,serif;line-height:1.1;letter-spacing:-.036em;margin:0}
h1{font-size:clamp(32px,4.2vw,53px)}
.intro{max-width:780px;font-size:16px;color:var(--muted);margin:13px 0 23px}
.switch{display:flex}
button,input,select{background:white;border:1px solid #bdc9c4;color:var(--ink);border-radius:5px;
 font:500 14px system-ui,sans-serif;padding:8px 12px;min-height:38px}
button,select,summary{cursor:pointer}
button:hover,select:hover{border-color:var(--sea)}
button[aria-pressed=true]{background:var(--ink);border-color:var(--ink);color:white}
.switch button:first-child{border-radius:6px 0 0 6px}
.switch button:last-child{border-radius:0 6px 6px 0}
.overview{display:grid;grid-template-columns:34% 1fr;background:white;border:1px solid var(--edge);border-radius:10px}
.summary,.allocation{padding:23px 25px}
.summary{border-right:1px solid var(--edge)}
#size{font-size:39px;margin:8px 0 12px}
#size small{font:15px system-ui,sans-serif;letter-spacing:0;color:var(--muted)}
#composition{display:flex;gap:2px;height:8px;border-radius:4px;overflow:hidden;margin-bottom:12px}
.legend{font-size:13px;gap:6px;padding-top:6px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:7px}
.legend b{font-weight:550}
#bars{display:grid;grid-template-columns:1fr 1fr;column-gap:24px;margin:14px 0 13px}
.bar{display:grid;grid-template-columns:58px 1fr 54px;align-items:center;gap:5px;font-size:13px;min-height:25px}
.bar b{text-align:right;font-weight:500}
.track{height:9px;background:#eff3f0;border-radius:2px}
.track i{display:block;height:100%;border-radius:2px;background:var(--pale)}
.bar.major i{background:var(--sea)}
#focus{color:var(--muted);font-size:13px}
.filters{margin:26px 0 12px;align-items:flex-end}
label{display:grid;gap:4px;font:500 13px/1.5 system-ui,sans-serif}
label>input{width:190px}
#count{margin-left:auto;color:var(--muted);align-self:flex-end;padding:8px 0;font-size:13px}
.window{overflow:auto;max-height:70vh;background:white;border:1px solid var(--edge);border-radius:8px}
.sheet{min-width:895px}
.matrix{display:grid;grid-template-columns:minmax(175px,1fr) 64px repeat(12,minmax(50px,1fr));align-items:center;
 padding:0 13px;min-height:36px;text-align:center}
.matrix span:first-child{text-align:left}
.matrix span:nth-child(2){text-align:right;padding-right:12px}
.column{position:sticky;top:0;background:#eff3f0;color:#354e54;font-size:12px;font-weight:600;
 min-height:42px;z-index:2;border-bottom:1px solid var(--edge)}
details{border-bottom:1px solid #edf1ec}
summary{list-style:none;font:13px/1.55 var(--mono)}
summary::-webkit-details-marker{display:none}
summary:hover,details[open] summary{background:#ebf7f1}
summary span:first-child:before{content:"+";display:inline-block;width:19px;color:var(--sea)}
details[open] summary span:first-child:before{content:"−"}
.mark{display:block;font:18px/1 system-ui,sans-serif;color:var(--sea)}
.miss{color:#cdd6d4}
.active{background:#d5f2e7;color:var(--ink)}
.source{background:#143035;color:#deeee6;padding:14px 18px}
.source div{color:#a6dace;font:12px/1.6 var(--mono);margin-bottom:8px}
pre{white-space:pre;overflow:auto;max-height:430px;margin:0;font:13px/1.55 var(--mono)}
footer{margin-top:26px;max-width:900px}
footer h2{font-size:28px}
footer p,#empty{color:var(--muted);font-size:14px;margin:8px 0}
#empty{padding:16px}
:focus-visible{outline:3px solid #bb6e37;outline-offset:-2px}
@media(max-width:910px){
 .overview{grid-template-columns:1fr}.summary{border:none;border-bottom:1px solid var(--edge)}
 .summary,.allocation{padding:17px}
}
@media(max-width:600px){
 #bars{grid-template-columns:1fr}
 .filters{display:grid;grid-template-columns:1fr 1fr;gap:8px}
 label,select,label>input{min-width:0;width:100%}
 #count{grid-column:1/3;margin:0;padding:0}
 .sheet{min-width:970px}
 .matrix span:first-child{position:sticky;left:-13px;background:inherit;padding-left:10px}
 summary{background:white}
 .source{position:sticky;left:0;width:calc(100vw - 36px)}
}
"""

SCRIPT = """
const el=id=>document.getElementById(id)
const {labels,tasks,stages}=JSON.parse(el('data').textContent)
const fmt=x=>x.toLocaleString('en-US')
const node=(tag,cls,text='')=>{
 const x=document.createElement(tag)
 if(cls)x.className=cls
 x.textContent=text
 return x
}
const task=el('task'),scope=el('scope'),find=el('search')
let current=1
labels.forEach((label,i)=>{
 task.add(new Option(label,i))
 const heading=node('span','',label)
 heading.title=tasks[i]
 document.querySelector('.column').append(heading)
})
function show(){
 const f=stages[current].functions,s=scope.value,q=find.value.toLowerCase().trim()
 const selected=task.value===''?-1:Number(task.value)
 const group=n=>n===0?'unseen':n===1?'single':'shared'
 const items=f.filter(x=>(s==='all'||group(x.tasks.length)===s)
     &&(selected===-1||x.tasks.includes(selected))&&x.name.toLowerCase().includes(q))
 items.sort((a,b)=>b.tasks.length-a.tasks.length||b.bytes-a.bytes||a.line-b.line)
 const matrix=el('matrix')
 matrix.replaceChildren()
 el('count').textContent=items.length+' of '+f.length+' routines'
 document.querySelectorAll('.column span').forEach((x,i)=>x.classList.toggle('active',i>=2&&i-2===selected))
 if(!items.length)matrix.append(node('p','', 'No matches. Try another filter or clear the search.'))
 for(const x of items){
  const row=node('details'),title=node('summary','matrix')
  const name=node('span','',x.name)
  name.title='Open '+x.name
  const used=x.tasks.map(j=>labels[j]).join(', ')||'No observed entry'
  title.setAttribute('aria-label',x.name+', '+fmt(x.bytes)+' bytes. '+used)
  title.append(name,node('span','',fmt(x.bytes)))
  labels.forEach((label,i)=>{
   const hit=x.tasks.includes(i),cell=node('span',hit?'mark':'mark miss',hit?'●':'·')
   cell.title=label+' — '+(hit?'entered':'no entry observed')
   cell.setAttribute('aria-hidden','true')
   title.append(cell)
  })
  const block=node('div','source')
  block.append(node('div','',stages[current].label+' · line '+x.line+' · '+used),node('pre','',x.source))
  row.append(title,block)
  matrix.append(row)
 }
 el('matrix').parentElement.parentElement.scrollTo(0,0)
}
function select(i){
 current=i
 const r=stages[i],a=r.groups
 el('expanded').setAttribute('aria-pressed',String(i===0))
 el('consolidated').setAttribute('aria-pressed',String(i===1))
 el('size').replaceChildren(fmt(r.bytes),node('small','',' bytes'))
 el('legend').replaceChildren()
 el('composition').replaceChildren()
 for(const [group,n,color] of [
  ['Multiple tasks',a.multi_task,'#007763'],['One task',a.single_task,'#98cbbd'],
  ['No entry',a.unseen,'#b26041'],['Module text',{bytes:r.module},'#879397']]){
  const part=node('i')
  part.style.background=color
  part.style.flex=String(n.bytes)
  el('composition').append(part)
  const legend=node('div','legend'),label=node('span'),icon=node('i')
  icon.style.background=color
  label.append(icon,group+(n.functions===undefined?'':' ('+n.functions+')'))
  legend.append(label,node('b','',fmt(n.bytes)))
  el('legend').append(legend)
 }
 const bars=labels.map((label,j)=>({label,j,size:0}))
 for(const f of r.functions)if(f.tasks.length===1)bars[f.tasks[0]].size+=f.bytes
 bars.sort((a,b)=>b.size-a.size)
 el('bars').replaceChildren()
 bars.forEach(({label,j,size},index)=>{
  const row=node('div',index<3?'bar major':'bar')
  const track=node('div','track'),bar=node('i')
  bar.style.width=100*size/Math.max(1,bars[0].size)+'%'
  track.append(bar)
  row.title=tasks[j]
  row.append(node('span','',label),track,node('b','',fmt(size)))
  el('bars').append(row)
 })
 const top=bars.slice(0,3),total=top.reduce((s,t)=>s+t.size,0)
 el('focus').textContent=top.map(x=>x.label).join(' + ')+' account for '+fmt(total)+' bytes, or '+
    (100*total/r.bytes).toFixed(1)+'% of the entire source.'
 show()
}
el('expanded').onclick=()=>select(0)
el('consolidated').onclick=()=>select(1)
scope.onchange=task.onchange=find.oninput=show
el('clear').onclick=()=>{scope.value='shared';task.value='';find.value='';show()}
select(1)
"""


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('root', nargs='?', type=Path, default=Path(__file__).resolve().parents[1])
    print(render(parser.parse_args().root))
