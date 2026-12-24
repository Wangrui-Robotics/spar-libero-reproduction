"use strict";
const el = id => document.getElementById(id);
function add(parent, name, text) {
  const node = document.createElement(name);
  if (text !== undefined) node.textContent = text;
  parent.append(node);
  return node;
}
const {stats, labels, turns, tasks, rows} = BENCH;
const number = n => n.toLocaleString("en-US");
[
  ["任务成功率", stats.success_pct.toFixed(2)+"%", number(stats.wins)+" / "+number(stats.episodes)+" 局"],
  ["与论文相差", stats.delta_pp.toFixed(2)+" pp", "论文 99.55% · 少 9 局"],
  ["模型决策", number(stats.turns), number(stats.steps)+" 个控制步"],
  ["去首轮延迟中位数", stats.warm_median_ms+" ms", "每局排除第 1 轮"]
].forEach(([name,value,sub]) => {
  const div=add(el("metrics"),"div");
  add(div,"span",name); add(div,"b",value); add(div,"small",sub);
});
let frame=0, timer=null;
function pause() {
  clearInterval(timer); timer=null; el("play").textContent="播放";
}
function show(n) {
  frame=Math.max(0,Math.min(n,turns.length-1));
  const r=turns[frame];
  for(const cam of ["agentview","wrist"]) {
    const file="frames/"+String(frame).padStart(2,"0")+"_"+cam+".png";
    el(cam).src=BENCH.images?.[file] || file;
  }
  el("index").textContent="TURN "+String(frame).padStart(2,"0")+" / 14";
  el("progress").value=frame;
  el("outcome").textContent=r.success?"放置成功":frame===0?"初始状态":r.outcome;
  el("distance").textContent=r.xy_cm.toFixed(2);
  el("gap").textContent=r.state.gripper.width.toFixed(1)+" cm";
  el("contact").textContent=r.contact?"有":"无";
  el("steps").textContent=turns.slice(0,frame+1).reduce((a,x)=>a+x.executed,0);
  el("note").textContent=frame===0?"观察两只黑碗的位置。目标是盘子与小烤盅之间的那一只。":
    r.success?"碗已接触盘子，环境判定任务成功。此时尚不能推断夹爪已完全松开。":
    "本轮末端位移指令（cm）　"+["x","y","z"].map(k=>k.toUpperCase()+" "+r.action.arm[k].toFixed(1)).join("　");
  el("prev").disabled=frame===0; el("next").disabled=frame===14;
  if(frame===14) pause();
}
el("play").onclick=()=>{
  if(timer!==null) return pause();
  if(frame===14) show(0);
  el("play").textContent="暂停";
  timer=setInterval(()=>show(frame+1),850);
};
el("progress").oninput=e=>{pause();show(Number(e.target.value));};
el("prev").onclick=()=>{pause();show(frame-1);};
el("next").onclick=()=>{pause();show(frame+1);};
el("last").onclick=()=>{pause();show(14);};
show(0);

let page=0;
const size=10;
labels.forEach((title,i)=>{
  const s=stats.suites[title];
  add(el("suite"),"option",title).value=String(i);
  const b=add(el("suites"),"button",title);
  add(b,"b",s.pct.toFixed(1)+"%");
  const bar=add(b,"span"); bar.className="bar";
  add(bar,"u").style.width=s.pct+"%";
  add(b,"span",s.wins+"/500　"+(s.gap_pp>0?"+":"")+s.gap_pp.toFixed(1)+" pp");
  b.onclick=()=>{
    el("suite").value=el("suite").value===String(i)?"":String(i);
    el("status").value="all"; el("query").value="";
    refresh();
  };
});
function refresh() {page=0;draw();}
function draw() {
  const group=el("suite").value, status=el("status").value;
  const q=el("query").value.trim().toLowerCase().replace(/^#/,"");
  [...el("suites").children].forEach((b,i)=>b.setAttribute("aria-pressed",String(group===String(i))));
  const result=rows.filter(([id,s,t,,win,code])=>{
    if(group!==""&&Number(group)!==s) return false;
    if(status!=="all" && (status==="won")!==win) return false;
    return !q || (/^\d+$/.test(q)?id===Number(q):(tasks[s][t]+code+labels[s]).toLowerCase().includes(q));
  });
  const first=page*size, end=Math.min(result.length,first+size);
  const body=el("rows");body.replaceChildren();
  for(const [id,s,t,start,win,code,n,steps,ms] of result.slice(first,end)) {
    const tr=add(body,"tr");
    for(const cell of ["#"+id,labels[s]+" "+t+" / "+start,tasks[s][t],n,steps,ms.toFixed(2),code]) add(tr,"td",cell);
    tr.lastChild.className=win?"good":"bad";
  }
  if(!result.length) add(add(body,"tr"),"td","没有匹配记录。试试切换到全部结果。").colSpan=7;
  el("count").textContent=(result.length?first+1:0)+"–"+end+" / "+number(result.length)+" 局";
  el("back").disabled=page===0;el("more").disabled=end>=result.length;
}
el("clear").onclick=()=>{el("query").value="";el("suite").value="";el("status").value="lost";refresh();};
el("query").oninput=el("suite").onchange=el("status").onchange=refresh;
el("back").onclick=()=>{page--;draw();};
el("more").onclick=()=>{page++;draw();};
draw();
