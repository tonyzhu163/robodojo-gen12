"""Render a local comparison of command sensitivity across instructions."""
import argparse
import json
from pathlib import Path

import choice_scope as scope
import decisions
import replay
from replay import require

LABELS = {
    'pack_objects_into_box':'Pack objects','sort_nesting_dolls_by_size':'Sort dolls',
    'stack_blocks':'Stack blocks','stack_bowls':'Stack bowls',
    'arrange_largest_number':'Arrange digits','hang_mugs':'Hang mugs',
    'sweep_blocks':'Sweep blocks','store_laptop_and_headphones':'Store laptop',
    'make_toast':'Make toast','fold_clothes':'Fold clothes',
    'push_T':'Push T','pour_liquid_into_cup':'Pour liquid',
}
TESTS = {
    'first support':('Placement','Keep the first candidate',
        'A single site replaces the list of possible handoffs and bases. This changes which alternatives are available and can also suppress a handoff.'),
    'no smoothing':('Motion','Remove joint smoothing',
        'Skip the three-point average on arm targets in paths containing a narrow grip. The command count and gripper targets stay fixed.'),
    'first scale':('Scale','Use one size hypothesis',
        'Let only the first candidate set the reference scale. All candidates remain available to fill the group.'),
    'ignore footprint':('Overlap','Ignore occupied area',
        'Exclude the selected point itself but permit overlapping footprints in the scale matcher.'),
    'no pad guard':('Contact','Skip the pad clearance check',
        'Use the initial contact height without adjusting for a tilted pad near the table.'),
    'no half-turn':('Wrist','Remove the optional half-turn',
        'Keep the original orientation for unloaded paths. The separate loaded orientation search is unchanged.'),
    'first arm':('Hand','Try just the first arm',
        'Keep the first side ranked by reach even if the other side might succeed after a failed attempt.'),
    'control':('Control','Add parentheses only',
        'The extra pair of parentheses preserves the condition. Any changed command here would invalidate the comparison.'),
}


def prepare(raw,profile,result):
    scope.validate(raw,profile,result)
    require(set(LABELS)==replay.CLEAN and set(TESTS)==set(scope.CHANGES),'display inventory')
    tasks = list(LABELS)
    samples = []
    for k,(short,title,description) in TESTS.items():
        fn,original,replacement = scope.CHANGES[k]
        counts = []
        for task in tasks:
            row = result['changes'][k].get(task,{})
            counts.append([sum(row.values())-row.get('equal',0),sum(row.values()),
                           result['opening']['changed'][k][task]])
        samples.append(dict(name=short,title=title,body=description,fn=fn,
                            original=original,replacement=replacement,counts=counts))
    return dict(tasks=list(LABELS.values()),samples=samples)


def render(root):
    raw = replay.regular(root/'reference/final.py')
    profile = replay.parse(replay.regular(root/'docs/decisions.json'))['w03']
    result = replay.parse(replay.regular(root/'docs/choice-scope.json'))
    payload = json.dumps(prepare(raw,profile,result),ensure_ascii=True,separators=(',',':'))
    return PAGE.replace('@payload@',payload.replace('<',r'\u003c'))


PAGE = r"""<!doctype html>
<html lang="en"><head>
<meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>RoboDojo · Shared decisions</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f4f6f3;color:#193732;font:15px/1.5 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main{margin:auto;max-width:1250px;padding:36px 4% 56px}
header,.tools,.scale,nav{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
header,.tools{justify-content:space-between}header,small{font-size:12px;letter-spacing:.09em;font-weight:680;text-transform:uppercase;color:#3c635c}
a{color:#146863;text-underline-offset:3px}
h1{font-size:clamp(31px,4vw,45px);line-height:1.1;letter-spacing:-.045em;margin:24px 0 10px}
p{margin:0 0 15px;color:#4e655f;max-width:86ch}h2{margin:7px 0 12px;line-height:1.13;font-size:24px;letter-spacing:-.026em}
.tools{margin:24px 0 15px}.tools>div{display:flex;gap:3px;padding:4px;border:1px solid #cfdbd7;background:#eaf0ed;border-radius:12px}
button{font:inherit;cursor:pointer;border-radius:8px;border:0;color:inherit;background:transparent}
button:focus-visible,a:focus-visible{outline:3px solid #d06a2c;outline-offset:2px}
#pick{display:none}#decision{padding:8px 12px;border:1px solid #aac0b7;max-width:100%;background:white;border-radius:7px;color:inherit;font:inherit}
.tools button{padding:7px 14px;font-weight:600}.tools button[aria-pressed=true]{color:#fff;background:#175d54}
.scale{font-size:13px;color:#4c615d}.key{display:inline-block;width:70px;height:9px;border-radius:3px;background:linear-gradient(90deg,#edf5f1,#85c6b4,#116a5c)}
.layout{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:16px}
.pane,aside{background:white;border-radius:16px;border:1px solid #d8e3df}
.pane{overflow:auto;padding:14px 12px 18px}aside{padding:23px;overflow:hidden}
table{width:100%;border-spacing:4px;table-layout:fixed;min-width:740px}
th:first-child{width:112px;text-align:left;position:sticky;left:-1px;background:white;z-index:1}
th{font-size:12px;font-weight:620}thead th{padding-bottom:3px}
th button{font-size:12px;font-weight:650;letter-spacing:-.02em;padding:8px 1px;width:100%}
th button[aria-pressed=true]{background:#163c37;color:white}
td{height:35px;font-size:12px;text-align:center;border-radius:5px;white-space:nowrap}
td.hot{box-shadow:inset 0 0 0 1.5px #1b5046}td.none{color:#91a29f;background:#f6f8f7}
#summary{margin:17px 0;padding:13px 0;border:solid #d9e2df;border-width:1px 0}
#summary strong{display:block;font-size:29px;font-weight:610;letter-spacing:-.035em;line-height:1.1}
#summary div{font-size:14px;color:#49625b;margin-top:4px}
#fn{color:#18665b;font-weight:620}pre{background:#f1f5f3;padding:11px;white-space:pre-wrap;overflow-wrap:anywhere;border-radius:7px;margin:4px 0 12px}
code,pre{font:13px/1.48 ui-monospace,monospace}aside p{font-size:14px}
footer{padding-top:17px}footer p{font-size:14px;max-width:100ch}
@media(max-width:1100px){.layout{grid-template-columns:1fr}aside{display:grid;grid-template-columns:1fr 1fr;gap:22px}td{height:30px}}
@media(max-width:820px){#pick{display:flex;align-items:center;flex-wrap:wrap;gap:8px;margin-bottom:15px}table{min-width:0}th:first-child{width:53%}td,th,th button{font-size:14px}table td:not(.hot):not(.focus),th:has(button[aria-pressed=false]){display:none}.tools{margin:15px 0}.scale{gap:8px}header{gap:6px}}
@media(max-width:640px){main{padding:22px 12px}aside{display:block}h1{font-size:32px}.pane{padding:7px}header{font-size:11px}.tools button{font-size:13px;padding:7px 10px}}
</style></head>
<body><main>
<header>RoboDojo Gen12 · Clean seed 0<nav><a href="practice.html">Scores</a><a href="choices.md">Research notes</a></nav></header>
<h1>Which choices change the next move?</h1>
<p>We changed one rule at a time while keeping the camera images and instruction fixed. Each cell shows how often the robot would issue a different command. Select a column to inspect the edit.</p>
<div class="tools"><div role="group" aria-label="Input collection"><button id="history">511 histories</button><button id="opening">240 opening views</button></div>
<span class="scale">No change <span class="key"></span> Every time</span></div>
<label id="pick">Choice <select id="decision"></select></label>
<div class="layout"><section class="pane" aria-label="Changes by task" tabindex="0">
<table><thead id="head"></thead><tbody id="rows"></tbody></table>
</section>
<aside aria-live="polite"><div><small id="fn"></small><h2 id="title"></h2><p id="body"></p><div id="summary"></div></div>
<div><small>Original rule</small><pre id="original"></pre><small>Temporary test</small><pre id="replacement"></pre></div></aside>
</div><footer><p id="denominator"></p>
<p>The test stops at the first different target, queue length or end signal. A change can help or hurt. The simulator did not execute these edits. The tests overlap and their counts cannot be summed.</p>
</footer>
<script>
const data=@payload@;
const get=id=>document.getElementById(id)
const add=(tag,parent,text='')=>{const node=document.createElement(tag);node.textContent=text;parent.append(node);return node}
let survey=false,selected=0
const header=add('tr',get('head'))
add('th',header,'Task')
const options=data.samples.map((s,i)=>{
 add('option',get('decision'),s.name+' · '+s.title).value=i
 const h=add('th',header),b=add('button',h,s.name)
 h.scope='col';b.title=s.title;b.onclick=()=>{selected=i;update()}
 return b
})
function update(){
 get('decision').value=selected
 const row=get('rows');row.replaceChildren()
 get('history').setAttribute('aria-pressed',String(!survey))
 get('opening').setAttribute('aria-pressed',String(survey))
 options.forEach((b,i)=>b.setAttribute('aria-pressed',String(i===selected)))
 let n=0,changes=0,changedTasks=0,entered=0
 data.tasks.forEach((name,k)=>{
  const tr=add('tr',row);add('th',tr,name).scope='row'
  data.samples.forEach((s,i)=>{
   const [x,c,y]=s.counts[k],v=survey?y:x,m=survey?20:c
   const td=add('td',tr,m?v+' / '+m:'–')
   td.title=name+' · '+s.title+' · '+(m?v+' differences out of '+m:'routine never entered')
   if(m){
    const f=v/m
    td.style.backgroundColor='rgb('+[237-220*f,245-139*f,241-149*f].map(Math.round).join(',')+')'
    td.style.color=f>.66?'white':'#153733'
   }else td.className='none'
   if(i===selected){td.classList.add('focus');if(m){td.classList.add('hot');entered++}
    n+=m;changes+=v;changedTasks+=Number(v>0)}
  })
 })
 const chosen=data.samples[selected]
 for(const field of ['title','body','fn','original','replacement'])get(field).textContent=chosen[field]
 const box=get('summary');box.replaceChildren()
 add('strong',box,changes+' / '+n)
 add('div',box,survey?'opening plans changed':'histories with changed commands')
 add('div',box,changedTasks+' of '+entered+' tasks affected')
 get('denominator').textContent=survey?
 'Each task has 20 distinct clean opening views. We compared the fixed clearing movement and the next queue only. Decisions made later in an episode are invisible here.':
 'Each denominator counts the recordings where the original program entered the edited function. A dash means it never entered. Recording lengths vary and practice layouts repeat.'
}
get('decision').onchange=()=>{selected=Number(get('decision').value);update()}
get('opening').onclick=()=>{survey=true;update()}
get('history').onclick=()=>{survey=false;update()}
update()
</script></main></body></html>
"""


if __name__=='__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--write',action='store_true')
    args = parser.parse_args()
    page = render(scope.ROOT)
    target = scope.ROOT/'docs/primitives.html'
    if args.write:
        target.write_text(page)
    require(page.encode()==replay.regular(target),'stale map')
    print('Verified',len(TESTS),'choices across',len(LABELS),'tasks')
