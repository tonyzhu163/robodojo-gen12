"""An offline comparison of the official clean practice checks.

Feed render() the validated panels and pooled frontier from study.py. The plot
uses every scheduled slot, including interrupted runs and missing results.
The optional sensitivity view excludes whole interrupted checks from the plot.
"""
import argparse
import json
import re
from study import frontier
from pathlib import Path
from trials import TASKS, require, read

ORDER = sorted(TASKS.values())


def data(panels, front):
    members = {p['policy_sha256'] for p in front}
    restricted = {p['policy_sha256'] for p in frontier(panels, complete_only=True)}
    checks, groups, full = [], {}, {}
    for r in panels:
        key = r['policy_sha256']
        require(re.fullmatch('[A-Za-z0-9 ]{1,32}',r['trial']) and r['phase'] in
                ('repeat','formatting','expand','algorithmic'), 'invalid panel label')
        require(r['seed'] == 0 and r['eval_num'] == 20 and not r['trace']
                and r['mode'] == 'official-fast' and r['num_envs'] == 10
                and sorted(r['bits']) == ORDER, 'expected a full clean check')
        outcomes = [r['bits'][t] for t in ORDER]
        require(all(len(x) == 20 and set(x) <= set('01-') for x in outcomes),
                'bad practice slots')
        wins = sum(x.count('1') for x in outcomes)
        missing = sum(x.count('-') for x in outcomes)
        require(r['successes'] == wins and r['missing'] == missing, 'bad counts')
        checks.append(dict(name=r['trial'], parent=r['parent'], kind=r['phase'],
                           size=r['policy_bytes'], key=key, slots=outcomes,
                           wins=wins, missing=missing, complete=r['complete']))
        if r['complete']:
            require(not missing, 'incomplete panel')
        for view, active in ((groups, members), (full, restricted)):
            if view is full and not r['complete']:
                continue
            g = view.setdefault(key, dict(key=key,size=r['policy_bytes'],names=[],
                                          wins=0,count=0,missing=0,frontier=key in active))
            require(g['size'] == r['policy_bytes'], 'size drift')
            g['names'].append(r['trial'])
            g['wins'] += wins
            g['missing'] += missing
            g['count'] += 1
    require(groups and members <= groups.keys(), 'unknown frontier point')
    def by_size(view):
        return sorted(view.values(),key=lambda g:g['size'])
    return dict(tasks=ORDER, checks=checks, groups=by_size(groups), full=by_size(full))


def render(panels, front):
    text = json.dumps(data(panels,front), ensure_ascii=True, separators=(',',':'))
    return PAGE.replace('DATA_JSON', text.replace('<', r'\u003c'))


PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>RoboDojo Gen12 · Success and program size</title>
<style>
:root{color-scheme:light;--ink:#1b332f;--line:#d8e1de;--soft:#506661;--mint:#006f5b;--rust:#ae3d20;--navy:#314b80}
*{box-sizing:border-box}body{background:#f3f6f3;margin:0;color:var(--ink);font:15px/1.48 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{max-width:1170px;margin:auto;padding:34px 4% 52px}h1,h2,p{margin:0}h1{font-size:clamp(28px,4vw,44px);letter-spacing:-.045em;line-height:1.12;margin:6px 0 10px}
.eyebrow{font:700 12px ui-monospace,monospace;color:var(--mint);letter-spacing:.1em;text-transform:uppercase}
h2{font-size:21px;letter-spacing:-.035em;margin-bottom:4px}p{max-width:78ch;color:var(--soft)}article{border:1px solid var(--line);background:white;border-radius:15px;padding:21px;margin:21px 0}
.top,.controls,.legend,.counts{display:flex;align-items:center;gap:14px;flex-wrap:wrap}.top{justify-content:space-between}
.grid{display:grid;grid-template-columns:minmax(0,1fr) minmax(255px,31%);gap:22px;align-items:start}
button,select{font:inherit;color:inherit;border:1px solid #bbccc7;background:white;padding:6px 10px;border-radius:7px;cursor:pointer}
button:hover,button:focus-visible,select:focus-visible{border-color:var(--mint);background:#ebf8f1}
select{margin-left:6px;max-width:170px}
table{width:100%;border-collapse:collapse;font-size:14px;text-align:right}
th,td{border-bottom:1px solid var(--line);padding:5px 7px}
th{font-weight:600;color:var(--soft)}th:first-child,td:first-child{text-align:left;padding-left:0}
tr:last-child td{border:0}tr.active{background:#ebf6ef}
td button{font-size:13px;padding:3px 6px}
strong{font-size:25px;letter-spacing:-.025em;font-weight:650}
aside{padding-top:18px}.numbers{padding:10px 0 4px}
.small,footer,.legend,aside p{color:var(--soft);font-size:13px}
.legend{align-items:center;margin:4px 0 10px;gap:11px}
.legend i{display:inline-block;width:10px;height:10px;border-radius:2px;margin-right:4px}
.win{fill:#98bfb3;background:#98bfb3}.miss{fill:#e5ebe9;background:#e5ebe9}
.gain{fill:var(--mint);background:var(--mint)}.loss{fill:var(--rust);background:var(--rust)}.unknown{fill:#8a719e;background:#8a719e}
.slot{display:inline-block;width:4.5%;margin-right:.5%;height:15px;vertical-align:middle;border-radius:2px}
.slot:nth-child(10){margin-right:2%}#match td:first-child{font-weight:525}
#match td:nth-child(2){width:40%;white-space:nowrap}#match td:last-child{width:10%}
.positive{color:var(--mint)}.negative{color:var(--rust)}.controls{margin-top:16px}
.scroll{overflow-x:auto}#match{min-width:600px}
svg{display:block;width:100%;height:auto;overflow:visible}svg text{font:13px system-ui;fill:var(--soft)}
svg [role=button]{cursor:pointer}svg [role=button]:focus{outline:1px solid var(--mint)}
#hash{overflow-wrap:anywhere;font:12px ui-monospace,monospace;line-height:1.6}
details{margin-top:12px}summary{cursor:pointer;font-weight:600}
@media(max-width:820px){.grid{grid-template-columns:1fr;gap:0}article{padding:15px}main{padding:25px 3%}aside{padding-top:2px}}
</style>
<main>
<div class="eyebrow">RoboDojo Gen12 · Practice · Seed 0</div>
<h1>Success and program size</h1>
<p>Each check runs a single Python file on the same 20 clean layouts for each of 12 instructions. We used these layouts during development. This page measures progress on those layouts.</p>
<article>
<div class="top"><h2>One point per program</h2><div class="top">
<label><input id="filter" type="checkbox"> Complete checks only</label>
<label><input id="zoom" type="checkbox"> Compact programs</label></div></div>
<div class="grid"><div>
<svg id="plot" viewBox="0 0 670 333" role="group" aria-label="Source bytes horizontally and mean success vertically"></svg>
<div class="legend"><span class="positive">◆ Observed frontier</span><span>● Other programs</span><span style="color:var(--navy)">◎ Selected source</span></div>
<p class="small"><span id="basis"></span> A program is on the frontier if no other program is at least as good on both measures and better on one.</p>
</div>
<aside><table><thead><tr><th>Checks</th><th>Bytes</th><th>Mean</th></tr></thead><tbody id="front"></tbody></table>
<div id="note" class="numbers" aria-live="polite"></div>
<p id="hash"></p>
</aside></div>
</article>
<article>
<h2>What changed on the same layouts?</h2>
<p>Select two checks, including interrupted ones. The left check is the reference. Each square represents one scheduled layout, in order.</p>
<div class="controls"><label>Reference<select id="older"></select></label><button id="flip" aria-label="Swap checks">⇄</button><label>Compare<select id="newer"></select></label><button id="parent">Compare with parent</button></div>
<div class="counts numbers" id="summary" aria-live="polite"></div>
<div class="legend"><span><i class="gain"></i>Gained</span><span><i class="loss"></i>Lost</span><span><i class="win"></i>Both passed</span><span><i class="miss"></i>Both missed</span><span><i class="unknown"></i>Missing in either</span></div>
<div class="scroll"><table id="match"></table></div>
<p id="missing" class="small"></p>
<details><summary>All checks and phase changes</summary><div class="scroll"><table id="all"></table></div></details>
</article>
<footer>Each raw source size includes all task logic. Formatting is measured separately from algorithmic changes. A rerun reuses layouts, so run-to-run changes reflect simulation variability as well as policy changes. This is a descriptive frontier. Ranking on unseen scenes requires a separate evaluation.</footer>
</main>
<script>
'use strict';
const data=DATA_JSON;
const $=id=>document.getElementById(id);
const checks=data.checks;
let groups=data.groups;
$('filter').disabled=!data.full.length;
const entry=id=>checks.find(d=>d.name===id);
const num=x=>x.toLocaleString('en-US'), pct=x=>(x*100).toFixed(2)+'%';
const delta=n=>(n>0?'+':n<0?'−':'')+num(Math.abs(n));
const css=n=>n>0?'positive':n<0?'negative':'';
const display={algorithmic:'Algorithms',formatting:'Formatting',repeat:'Repeat',expand:'Behavior'};
const svg=(tag,props,label='')=>{
 const elem=document.createElementNS('http://www.w3.org/2000/svg',tag);
 Object.entries(props).forEach(([k,v])=>elem.setAttribute(k,v));
 elem.textContent=label;return elem;
};
function select(name){
 $('newer').value=name;
 let a=entry(name);
 $('older').value=a.parent||checks[0].name;
 refresh();
}
function source(g){
 const button=document.createElement('button');
 button.textContent=g.names.join(' + ');
 button.addEventListener('click',()=>select(g.names[g.names.length-1]));
 return button;
}
function points(selected){
 const target=$('plot');
 target.replaceChildren();
 $('zoom').disabled=!groups.some(g=>g.size<=80000);
 if($('zoom').disabled)$('zoom').checked=false;
 const zoom=$('zoom').checked, visible=groups.filter(g=>!zoom||g.size<=80000);
 const left=65, right=650, top=21, bottom=281;
 const min=zoom?Math.max(0,Math.floor((Math.min(...visible.map(v=>v.size))-4000)/5000)*5000):0;
 const max=zoom?Math.ceil((Math.max(...visible.map(v=>v.size))+4000)/5000)*5000:Math.max(40000,Math.ceil(Math.max(...groups.map(v=>v.size))/40000)*40000);
 const rates=visible.map(g=>100*g.wins/(g.count*240));
 const low=zoom?Math.max(0,5*Math.floor((Math.min(...rates)-2)/5)):0;
 const high=zoom?Math.min(100,5*Math.ceil((Math.max(...rates)+2)/5)):100;
 const x=n=>left+(right-left)*(n-min)/(max-min),y=n=>bottom-(bottom-top)*(100*n-low)/(high-low);
 const draw=(...args)=>target.append(svg(...args));
 for(let i=0;i<=5;i++){
  const label=low+(high-low)*i/5,t=y(label/100);
  draw('line',{x1:left,y1:t,x2:right,y2:t,stroke:'#d8e1de'});
  draw('text',{x:left-10,y:t+5,'text-anchor':'end'},label+'%');
 }
 const step=zoom?(max-min>35000?10000:5000):40000;
 for(let i=min;i<=max;i+=step)draw('text',{x:x(i),y:bottom+22,'text-anchor':'middle'},i/1000+'k');
 draw('text',{x:(right+left)/2,y:327,'text-anchor':'middle'},'Python source bytes');
 let frontier=[];
 for(let g of visible)if(g.frontier)frontier.push([x(g.size),y(g.wins/(g.count*240))].join(','));
 if(frontier.length>1)draw('polyline',{points:frontier.join(' '),stroke:'#006f5b','stroke-width':2,fill:'none'});
 for(let g of [...visible].sort((a,b)=>Number(a.frontier)-Number(b.frontier))){
  const cx=x(g.size),cy=y(g.wins/(g.count*240));
  let label=g.names.join(' + ')+' · '+num(g.size)+' B · '+pct(g.wins/(g.count*240));
  const node=svg('g',{tabindex:0,role:'button','aria-label':label});
  node.append(svg('title',{},label));
  node.append(svg('circle',{cx,cy,r:10,fill:'transparent'}));
  if(g.key===selected.key)node.append(svg('circle',{cx,cy,r:11,fill:'none',stroke:'#314b80','stroke-width':2}));
  node.append(g.frontier?svg('rect',{x:cx-5,y:cy-5,width:10,height:10,fill:'#006f5b',transform:'rotate(45 '+cx+' '+cy+')'}):svg('circle',{cx,cy,r:4.7,fill:'#70837f',stroke:'white'}));
  const action=()=>select(g.names[g.names.length-1]);
  node.onclick=action;node.onkeydown=e=>{if(e.key===' '||e.key==='Enter'){e.preventDefault();action();}};
  target.append(node);
 }
}
function showTable(selected){
 const body=$('front');body.replaceChildren();
 for(let g of groups.filter(g=>g.frontier)){
  let tr=body.insertRow();if(g.key===selected.key)tr.className='active';
  tr.insertCell().append(source(g));tr.insertCell().textContent=num(g.size);
  tr.insertCell().textContent=pct(g.wins/(g.count*240));
 }
 const table=$('all');
 table.innerHTML='<tr><th>Check</th><th>Change</th><th>Parent</th><th>Bytes</th><th>Difference</th><th>Wins</th><th>Missing</th></tr>';
 for(let d of checks){
  let tr=table.insertRow();if(d===selected)tr.className='active';
  let btn=document.createElement('button');btn.textContent=d.name;btn.onclick=()=>select(d.name);
  tr.insertCell().append(btn);
  for(let text of [display[d.kind]||d.kind,d.parent||'—',num(d.size),d.parent?delta(d.size-entry(d.parent).size):'—',d.wins+'/240',d.missing])
   tr.insertCell().textContent=text;
 }
}
function refresh(){
 let a=entry($('older').value), b=entry($('newer').value);
 const full=$('filter').checked&&!$('filter').disabled;
 groups=full?data.full:data.groups;
 const skipped=checks.filter(v=>!v.complete).length, absent=checks.reduce((n,v)=>n+v.missing,0);
 $('basis').textContent=full?'Sensitivity view. The plot omits '+skipped+' interrupted checks.':'All '+checks.length+' checks count. Each point pools checks of identical bytes. The '+absent+' missing results count as failures.';
 $('parent').disabled=!b.parent;
 points(b);showTable(b);
 const g=groups.find(g=>g.key===b.key);
 $('note').innerHTML='<b>'+b.name+' · '+(display[b.kind]||b.kind)+'</b><br><strong>'+b.wins+'/240</strong> · '+pct(b.wins/240)+'<br>'+num(b.size)+' bytes';
 const note=document.createElement('p');
 const detail=g?'Source mean '+pct(g.wins/(240*g.count))+' over '+g.count+' check'+(g.count===1?'':'s')+(g.missing?' including '+g.missing+' missing results':'')+'.':'No complete check for this source.';
 note.textContent=(!b.complete?(full?'This check is omitted from the plot. ':'This check was interrupted. '):'')+detail;
 $('note').append(note);
 $('hash').textContent='SHA-256 '+b.key;
 const table=$('match');table.innerHTML='<tr><th>Instruction</th><th>20 layouts</th><th>'+a.name+'</th><th>'+b.name+'</th><th>Change</th></tr>';
 let gains=0,losses=0,missing=0;
 for(let [i,task] of data.tasks.entries()){
  const tr=table.insertRow(),cells=a.slots[i],other=b.slots[i];
  tr.insertCell().textContent=task.replaceAll('_',' ');
  let band=tr.insertCell();
  for(let j=0;j<20;j++){
   let k=cells[j]+other[j];
   const kind=({'01':'gain','10':'loss','11':'win','00':'miss'})[k]||'unknown';
   gains+=+(kind==='gain');losses+=+(kind==='loss');missing+=+(kind==='unknown');
   const sq=document.createElement('span');sq.className='slot '+kind;
   const state=c=>c==='1'?'pass':c==='0'?'miss':'missing';
   sq.title='Layout '+j+' · '+state(cells[j])+' → '+state(other[j]);
   sq.setAttribute('aria-label',sq.title);band.append(sq);
  }
  let u=cells.split('1').length-1,v=other.split('1').length-1;
  tr.insertCell().textContent=u;tr.insertCell().textContent=v;
  let cell=tr.insertCell();cell.className=css(v-u);cell.textContent=delta(v-u);
 }
 const diff=b.wins-a.wins;
 $('summary').innerHTML='<strong class="'+css(diff)+'">'+delta(diff)+' wins</strong><span>'+delta(b.size-a.size)+' bytes</span><b class="positive">'+gains+' gained</b><b class="negative">'+losses+' lost</b>';
 $('missing').textContent=missing?missing+' slots have at least one missing result. Missing slots score zero and are excluded from gains and losses.':'Both checks returned all 240 scheduled results.';
}
for(let id of ['older','newer']){
 for(let d of checks){let opt=document.createElement('option');opt.value=opt.textContent=d.name;$(id).append(opt)}
 $(id).onchange=refresh;
}
$('flip').onclick=()=>{const prev=$('older').value;$('older').value=$('newer').value;$('newer').value=prev;refresh()};
$('zoom').onchange=$('filter').onchange=refresh;
$('parent').onclick=()=>select($('newer').value);
select(checks[checks.length-1].name);
</script>
</html>
"""


if __name__ == '__main__':
    import study
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('evidence', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    proof = read(args.evidence)
    args.destination.write_text(render(study.verify(proof), proof['frontier']), encoding='utf-8')
