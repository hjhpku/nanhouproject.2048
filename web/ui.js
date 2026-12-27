// UI and session state. AI runs in a dedicated, offline worker.
(() => {
'use strict';
const $ = id => document.getElementById(id);
if(location.hostname==='hjhpku.github.io') $('reportLink').href='./F19-Uniform-2020.pdf';
const icon = name => '<svg aria-hidden="true"><use href="#i-'+name+'"/></svg>';
const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const storage = {
  get(k) { try { return JSON.parse(localStorage.getItem('nh2048.'+k)); } catch { return null; } },
  set(k,v) { try { localStorage.setItem('nh2048.'+k,JSON.stringify(v)); } catch {} }
};
const preview = [4,3,2,0,0,0,-4,-1,5,2,0,0,0,-1,-6,-7,1,7,6,0,-3,-5,-2,-1,1,4,5,0,0,0,-1,-4];
const palette = [
  ['dff8de','b8e8b9','93dfb1','5bd6ac','1bb995','07977f','086858','075049','163b3a','102c2c'],
  ['fff0ce','ffe09f','ffca71','ffad58','ff8941','ed622a','c84025','a12d23','84223d','561832']
];
let mode='zero', flipped=false, stage='home', seed, seq, actions=[], board, possible=[], turn=0;
let ticket=0, busy=false, paused=false, speed=1, task=null, worker=null;
let sound=storage.get('sound')!==false, audio=null;
const names={zero:'Zero',legacy:'2020 版',local:'玩家 2',watch:'2020 版'};
const teamNames=()=> {
  const names2 = [mode==='watch'?'Zero':mode==='local'?'玩家 1':'你', names[mode]];
  return flipped?names2.reverse():names2;
};
const cpu = seat => mode==='watch' ? ((seat===Number(flipped))?'zero':'legacy')
  : mode==='local'||seat===Number(flipped)?null:mode;
const boxes = Array.from({length:32},(_,i)=>{
  const node=document.createElement('button');
  node.className='square '+(i%8<4?'a':'b');
  node.dataset.cell=i;node.disabled=true;
  $('board').append(node);
  node.onclick=()=>human(i,true);
  return node;
});
const dirs=Array.from(document.querySelectorAll('[data-move]'));
dirs.forEach(el=>{
  const a=+el.dataset.move;
  el.innerHTML=icon('next');
  el.firstChild.style.transform='rotate('+[-90,90,180,0][a]+'deg)';
  el.onclick=()=>human(a,false);
});
function setAudio(){
  $('audioBtn').innerHTML=icon(sound?'sound':'mute');
  $('audioBtn').title=sound?'静音':'开启音效';
  $('audioBtn').setAttribute('aria-label',$('audioBtn').title);
}
function unlock() {
  if(!sound) return;
  try { audio ??= new AudioContext(); if(audio.state==='suspended') audio.resume().catch(()=>{}); } catch {}
}
function pop(merge=false) {
  if(!sound||!audio||audio.state!=='running'||speed>1)return;
  const t=audio.currentTime,osc=audio.createOscillator(),vol=audio.createGain();
  osc.frequency.setValueAtTime(merge?520:345,t);
  osc.frequency.exponentialRampToValueAtTime(merge?840:160,t+.075);
  vol.gain.setValueAtTime(.0001,t);
  vol.gain.exponentialRampToValueAtTime(.05,t+.008);
  vol.gain.exponentialRampToValueAtTime(.0001,t+.119);
  osc.connect(vol).connect(audio.destination);osc.start(t);osc.stop(t+.13);
}
$('audioBtn').onclick=()=>{sound=!sound;storage.set('sound',sound);setAudio();unlock();pop()};
setAudio();
function resetWorker(){
  if (worker) worker.terminate();
  worker=null;
  if(task) task.resolve(null);
  task=null;
}
function aiMove(ai) {
  if(!worker){
    const blob=new Blob([$('aiCode').textContent],{type:'text/javascript'});
    const url=URL.createObjectURL(blob);
    worker=new Worker(url);
    URL.revokeObjectURL(url);
    worker.onmessage=e=>{
      const receiver=task; task=null;
      if(!receiver)return;
      if(e.data.error)receiver.reject(new Error(e.data.error));
      else receiver.resolve(e.data.action);
    };
    worker.onerror=e=>{if(task)task.reject(new Error(e.message));resetWorker()};
  }
  return new Promise((resolve,reject)=>{
    task={resolve,reject};
    worker.postMessage({board,ply:turn,seq,ai});
  });
}
function paint(cells, legalSpots=[], highlights=[]) {
  boxes.forEach((el,i)=>{
    const s=cells[i], lv=Math.abs(s), allowed=legalSpots.includes(i);
    const own=allowed && ((i%8<4)===(turn%2===0));
    el.className='square '+(i%8<4?'a':'b')+(allowed?' legal':'')+(own?' home':'');
    el.disabled=!allowed;
    const pos=(1+Math.floor(i/8))+' 行 '+(1+i%8)+' 列';
    el.replaceChildren();
    if(s){
      const tile=document.createElement('span');
      tile.className='tile'+(lv>=10?' huge':lv>=7?' wide':'');
      tile.textContent=1<<lv;
      tile.style.setProperty('--face','#'+palette[Number(s<0)][Math.min(9,lv-1)]);
      tile.style.setProperty('--edge',s>0?'#0747372b':'#8d321d31');
      tile.style.setProperty('--type',lv>=6?'#fffcf1':s>0?'#11483d':'#66321d');
      el.append(tile);
      el.setAttribute('aria-label',pos+'，'+(s>0?'绿':'橙')+'方 '+(1<<lv));
      if(!reduced.matches&&highlights.includes(i)&&speed===1){
        tile.animate([{transform:'scale(.74)'},{transform:'scale(1.08)',offset:.65},{transform:'scale(1)'}],
          {duration:165,easing:'ease-out'});
      }
    }else{
      el.setAttribute('aria-label',pos+(allowed?(own?'，己方落子':'，给对方落子'):'，空格'));
      if(allowed) el.innerHTML='<span class="ghost">'+(own?'2':'+')+'</span>';
    }
  });
}
function banner(){
  const active=stage!=='home';
  const players=teamNames();
  $('mid').hidden=active;$('counter').hidden=!active;
  $('home').hidden=active;$('play').hidden=!active;
  document.querySelector('main').dataset.state=stage;
  ['A','B'].forEach((label,n)=>{
    $('name'+label).textContent=players[n];
    const own=active?board.filter(tile=>n?tile<0:tile>0).map(tile=>1<<Math.abs(tile)):[];
    $('meta'+label).textContent=active?'最大 '+Math.max(0,...own)+' · 面值 '+own.reduce((a,b)=>a+b,0)
      :n?'右侧领地':'左侧领地';
  });
  if(active){
    $('round').textContent=Math.min(500,1+(turn>>2));
    $('phase').innerHTML=Array.from({length:4},(_,i)=>'<i class="'+(turn===2000||i<=turn%4?'hot':'')+'"></i>').join('');
  }
}
function save(){
  if(stage==='active' && mode!=='watch'){
    storage.set('save',turn>0?{mode,flipped,seed,actions}:null);
  }
}
function landing(){
  ticket++;resetWorker();stage='home';paused=false;busy=false;speed=1;
  $('mode').value=mode;
  const poss=storage.get('save');
  $('resumeList').hidden=!poss;
  if(poss) $('resume').textContent='继续上次对局 · 第 '+(1+(poss.actions.length>>2))+' 回合';
  $('swap').lastChild.textContent=mode==='watch'?(flipped?'旧版先手':'Zero 先手'):
    mode==='local'?(flipped?'玩家 2 先手':'玩家 1 先手'):flipped?'我方后手':'我方先手';
  $('start').innerHTML=icon('play')+(mode==='watch'?'开始观战':'开始对局');
  banner();paint(preview);
}
function dialog(title,body){
  $('dialogTitle').textContent=title;
  $('content').innerHTML=body;
  if(!$('sheet').open) $('sheet').showModal();
}
function close(){ $('sheet').close(); }
$('close').onclick=close;
$('sheet').onclick=e=>{if(e.target===$('sheet'))close()};
$('sheet').addEventListener('close',()=>{if(stage==='active'&&!busy&&!paused)advance()});
$('rulesBtn').onclick=()=>{
  dialog('玩法说明',
    '<p><b>每回合分四步</b><br>绿方落子 → 橙方落子 → 绿方移动 → 橙方移动。没有合法动作时自动跳过。</p>'+
    '<p><b>落子 · 看清归属</b><br>点虚线框里的 2，给自己加一枚棋子。也可以点对面任意 + 号，把 2 送给对手来堵住空格。己方落点由双方共享的随机序列指定。</p>'+
    '<p><b>移动 · 合并与吃子</b><br>用方向键、WASD 或在棋盘上滑动。己方棋子可以穿过本方空格，遇到相同面值就能合并，包括吃掉对方同值棋子。合并后的棋子归移动方。</p>'+
    '<p><b>胜负 · 从大到小比较</b><br>共 500 回合。先比最大棋子，再比该等级的数量，相同则逐级往下比。总面值只供参考。双方都彻底无法行动时，直接显示结局。</p>'+
    '<hr><small>Zero 使用第 500 代自博弈模型。2020 版移植自 F19 Uniform 的竞赛定稿。浏览器按搜索节点控制计算量，休闲对局不限时。</small>'+
    '<button id="ok" class="primary">知道了</button>');
  $('ok').onclick=close;
};
function actionBtn(name,text,cls='field'){return '<button class="'+cls+'" id="'+name+'">'+text+'</button>'}
function options(){
  dialog('对局菜单','<p>第 '+(1+(turn>>2))+' / 500 回合 · 种子 '+seed+'</p><small>当前及随后两回合的公开数列<br>'+
    seq.slice(turn>>2,(turn>>2)+3).join('　')+'</small>'+actionBtn('go','继续对局','primary')+
    actionBtn('again','重新开局')+actionBtn('exit',mode==='watch'?'退出观战':'保存并返回首页'));
  $('go').onclick=close;
  $('again').onclick=()=>{close();start()};
  $('exit').onclick=()=>{save();close();landing()};
}
function result(){
  const w=Duel.outcome(board), title=w===0?'平局':teamNames()[w>0?0:1]+(mode==='local'?' 获胜':' 赢了！');
  const counts=side=>Array.from({length:10},(_,i)=>board.filter(k=>k===side*(10-i)).length);
  const a=counts(1),b=counts(-1),level=a.findIndex((v,i)=>v!==b[i]);
  dialog(title,'<p>'+ (level<0?'双方各级棋子数量相同。':'胜负由面值 <b>'+(1<<(10-level))+'</b> 的棋子决定，绿方 '+a[level]+' 枚，橙方 '+b[level]+' 枚。')+'</p>'+
    actionBtn('again','再来一局','primary')+actionBtn('exit','返回首页'));
  $('again').onclick=()=>{close();start()};
  $('exit').onclick=()=>{close();landing()};
}
function restart(saved){
  ticket++;resetWorker();turn=0;board=Array(32).fill(0);actions=[];paused=false;busy=false;speed=1;
  if(saved){mode=saved.mode;flipped=saved.flipped}
  seed=saved?saved.seed:crypto.getRandomValues(new Uint32Array(1))[0];
  seq=Duel.sequence(seed);
  if(saved){
    for (const act of saved.actions){
      if(!Duel.legal(board,turn,seq).includes(act))throw Error('Invalid position');
      board=Duel.step(board,turn++,seq,act);actions.push(act);
    }
  }
  stage='active'; $('speed').textContent='1×';$('toggle').textContent='暂停';
  advance();
}
function start(saved=null){
  unlock();
  try{restart(saved)}
  catch(err){
    console.error(err);storage.set('save',null);landing();
    dialog('无法继续','上次对局的存档无法读取，请开新局。');
  }
}
$('mode').onchange=e=>{mode=e.target.value;landing()};
$('swap').onclick=()=>{flipped=!flipped;landing()};
$('start').onclick=()=>start();
$('resume').onclick=()=>start(storage.get('save'));

function setStatus(msg){
  $('status').innerHTML='<span class="dot '+(turn%2?'b':'')+'"></span>'+msg;
}
const yourTurn=()=>stage==='active'&&!busy&&!paused&&!$('sheet').open&&!cpu(turn%2);
function homeCell(){return possible.find(i=>i>=0&&((i%8<4)===(turn%2===0)))}
function render(highlights=[]){
  const me=cpu(turn%2)===null, place=turn%4<2, watch=mode==='watch', done=stage==='done';
  const subject=teamNames()[turn%2];
  banner();
  paint(board,!done&&me&&place?possible:[],highlights);
  $('undo').hidden=watch||done; $('undo').disabled=turn===0||!actions.some((v,i)=>v!==-1&&!cpu(i%2));
  $('spectate').hidden=!watch||done;
  $('pad').hidden=watch||place||done;
  $('own').hidden=watch||!place||done;
  $('menu').innerHTML=done?'返回首页':icon('menu')+'菜单';
  if(done){$('status').textContent='对局结束';$('detail').textContent='';return}
  $('own').disabled=!me||homeCell()===undefined;
  $('own').textContent=me?(homeCell()===undefined?'己方已满':'放在己方'):'等待落子';
  dirs.forEach(el=>el.disabled=!me||!possible.includes(+el.dataset.move));
  if(watch&&paused)setStatus('观战已暂停');
  else if(!me) setStatus(subject+(place?' 正在落子…':' 正在移动…'));
  else if(!place) setStatus((mode==='local'?subject+' 移动':'轮到你移动')+' · 按方向键或滑动棋盘');
  else if(homeCell()===undefined)setStatus(subject+'的半场已满，请在对面落子');
  else if(possible.length===1)setStatus(subject+'的回合 · 点击虚线框落子');
  else setStatus((mode==='local'?subject+' 落子':'轮到你落子')+' · 点 2 留给自己，点 + 送给对手');
  $('detail').textContent='共 500 回合　 ·　'+(place?'落子':'移动')+'阶段　 ·　当前序列值 '+seq[turn>>2];
}
async function advance(highlights=[]){
  if(stage!=='active'||busy)return;
  let skips=0;
  while(turn<2000){
    possible=Duel.legal(board,turn,seq);
    if(possible[0]!==-1)break;
    actions.push(-1);turn++;
    if(++skips===4){
      while(turn<2000){actions.push(-1);turn++}
      break;
    }
  }
  if(turn===2000){
    stage='done'; resetWorker(); if(mode!=='watch')storage.set('save',null);
    render(highlights);result();return;
  }
  save(); render(highlights);
  const ai=cpu(turn%2);
  if(!ai||paused||$('sheet').open)return;
  busy=true;
  const epoch=ticket;
  try{
    const [action]=await Promise.all([
      possible.length===1?Promise.resolve(possible[0]):aiMove(ai),
      wait(speed===1?350:speed===4?85:0)
    ]);
    if(epoch!==ticket)return;
    if(!possible.includes(action))throw Error('Invalid AI action: '+action);
    busy=false;
    if(paused||$('sheet').open)return;
    await perform(action);
  }catch(err){
    if(epoch!==ticket)return;
    console.error(err);
    busy=false;resetWorker();
    dialog('电脑暂时无法走棋','<p>请用新版浏览器打开本页，或切换为双人同屏。</p>'+actionBtn('retry','重试','primary')+actionBtn('exit','返回首页'));
    $('retry').onclick=close;
    $('exit').onclick=()=>{close();landing()};
  }
}
async function perform(action){
  const epoch=ticket, isPlace=turn%4<2;
  busy=true;
  const trace=isPlace?[]:Duel.trace(board,turn%2===0?1:-1,action);
  const blink=isPlace?[action]:trace.filter(t=>t.merge).map(t=>t.to);
  const duration=(reduced.matches||speed>4)?0:(speed>1?52:136);
  pop(!isPlace&&blink.length>0);
  if(!isPlace&&duration>0){
    for(const {from,to} of trace){
      const piece=boxes[from].firstElementChild;
      if(!piece)continue;
      const dx=boxes[to].offsetLeft-boxes[from].offsetLeft,dy=boxes[to].offsetTop-boxes[from].offsetTop;
      piece.style.zIndex=3;
      piece.animate([{transform:'translate(0,0)'},{transform:'translate('+dx+'px,'+dy+'px)'}],
        {duration,easing:'cubic-bezier(.2,.65,.3,1)',fill:'forwards'});
    }
    await wait(duration);
  }
  if(epoch!==ticket)return;
  board=Duel.step(board,turn,seq,action);actions.push(action);turn++;
  busy=false;
  advance(blink);
}
function human(action,placement){
  if(!yourTurn()||placement!==(turn%4<2)||!possible.includes(action))return;
  unlock();perform(action);
}
$('own').onclick=()=>human(homeCell(),true);
$('menu').onclick=()=>stage==='done'?landing():options();
$('undo').onclick=()=>{
  let idx=actions.length-1;
  while(idx>=0&&(cpu(idx%2)||actions[idx]===-1))idx--;
  if(idx<0)return;
  storage.set('save',null);
  restart({mode,flipped,seed,actions:actions.slice(0,idx)});
};
$('toggle').onclick=()=>{
  paused=!paused;$('toggle').textContent=paused?'继续':'暂停';
  if(paused)setStatus('观战已暂停');
  else if(!busy)advance();
};
$('speed').onclick=()=>{
  speed=speed===1?4:speed===4?32:1;
  $('speed').textContent=speed===32?'极速':speed+'×';
};
const keys=['arrowup','arrowdown','arrowleft','arrowright','w','s','a','d'];
document.addEventListener('keydown',e=>{
  if(e.ctrlKey||e.metaKey||e.altKey||$('sheet').open||e.repeat)return;
  const k=e.key.toLowerCase();
  if(stage!=='active')return;
  if(k==='escape') {options();return}
  if(k==='z'&&!$('undo').disabled&&mode!=='watch'){$('undo').click();return}
  if(keys.includes(k)){e.preventDefault();human(keys.indexOf(k)%4,false)}
  if(k===' '&&yourTurn()&&turn%4<2){e.preventDefault();human(homeCell(),true)}
});
let down;
$('board').addEventListener('pointerdown',e=>{
  if(!yourTurn()||turn%4<2)return;
  down={x:e.clientX,y:e.clientY,id:e.pointerId};
  $('board').setPointerCapture(e.pointerId);
});
$('board').addEventListener('pointercancel',()=>down=null);
$('board').addEventListener('pointerup',e=>{
  if(!down||down.id!==e.pointerId)return;
  const dx=e.clientX-down.x,dy=e.clientY-down.y;
  down=null;
  if(Math.max(Math.abs(dx),Math.abs(dy))<16)return;
  human(Math.abs(dx)>Math.abs(dy)?(dx<0?2:3):(dy<0?0:1),false);
});
landing();
})();
