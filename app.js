/* Vector Arena frontend */
const $=s=>document.querySelector(s);
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const rarity={Common:"#a6b3c9",Uncommon:"#4ade80",Rare:"#38bdf8",Epic:"#c084fc",Legendary:"#fbbf24",Mythic:"#fb7185"};
const glyph={Operator:"◈",Banner:"▰",Charm:"◇",Spray:"✳",Emote:"✦",WeaponSkin:"▧"};
const slots=["Tag","Dash","Schild","Fokus","Relay"];
let token=sessionStorage.getItem("vector-token")||"", data=null, view="lobby", category="Alle",
    selected="default", art="", game=null, roomId=null, seq=0, pending=[], lastSig="", activeSlot=1,
    lastSlot=2, busy=false, stopped=false, toastTimer, moveTouch=[0,0], keys=new Set(), padPrev=[];
let pointer=null,fireHeld=false,lastFire=0;
const modal=$("#modal"), modalBody=$("#modalBody");
function toast(t){$("#toast").textContent=t;$("#toast").classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("#toast").classList.remove("show"),2600)}
function dialog(html){modalBody.innerHTML=html;if(!modal.open)modal.showModal();previews(modalBody)}
$("#closeModal").onclick=()=>modal.close();
function button(label,cmd,value="",cls="secondary"){
  return '<button class="'+cls+'" data-cmd="'+esc(cmd)+'" data-value="'+esc(value)+'">'+esc(label)+'</button>';
}
function navButton(label,v,cls="secondary"){return '<button class="'+cls+'" data-go="'+v+'">'+esc(label)+'</button>'}
function item(id){return data?.items.find(i=>i.id===id)}
function previewBlock(i){return '<div class="preview-host" data-preview="'+esc(i?.slot||"Operator")+'" data-id="'+esc(i?.id||"default")+'" data-color="'+esc(i?.color||"#ff9b37")+'"></div>'}
function previews(root){root.querySelectorAll("[data-preview]").forEach(el=>mountPreview(el,el.dataset.color,el.dataset.preview,el.dataset.id))}
function artBlock(color="#ff9b37"){return '<div class="art" style="--accent:'+color+'">'+art+'</div>'}
async function post(path,body){
  const res=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json","X-Vector-Version":window.VECTOR_VERSION||""},body:JSON.stringify(body)});
  if(res.status===426&&!document.querySelector("#updateRequired")){
    const overlay=document.createElement("div");overlay.id="updateRequired";overlay.className="update-required";
    overlay.innerHTML='<div><span class="menu-kicker">Vector Arena</span><h2>Update erforderlich</h2><p>Eine neue Spielversion ist verfügbar. Lade das Spiel neu, um weiterzuspielen.</p><button class="primary">Spiel aktualisieren</button></div>';
    overlay.querySelector("button").onclick=()=>location.reload();document.body.append(overlay);
  }
  const out=await res.json(); if(!res.ok)throw Error(out.error||"Verbindung fehlgeschlagen");return out;
}
async function cmd(action,value=""){
  if(busy)return false;
  busy=true;
  try {const d=await post("/api/cmd",{token,action,value});apply(d);return true}
  catch(e){toast(e.message);return false} finally{busy=false}
}
function partyCard(){
  const p=data.party, mine=p.members.find(m=>m.id===data.id);
  return '<article class="card"><div class="card-top"><span class="eyebrow">01 / Squad</span><span class="status">'+p.members.length+'/4</span></div>'+
    '<h3>Deine Party</h3>'+p.members.map(m=>'<div class="member"><span>'+esc(m.name)+(m.id===p.leader?' <small class="subtle">LEAD</small>':'')+'</span><span class="'+(m.ready?'ready':'subtle')+'">'+(m.ready?'Bereit':'Wartet')+'</span></div>').join("")+
    (data.invite?'<div class="detail"><p>Einladung von '+esc(data.invite)+'</p>'+button("Annehmen","accept","","primary")+'</div>':"")+
    '<div class="actions">'+button(mine?.ready?"Nicht bereit":"Bereit", "ready","", "secondary")+
    '<button class="secondary" data-dialog="party">Einladen</button></div></article>';
}
function renderLobby(){
  const p=data.party, profile=data.profile;
  const challenges=[["Spiele 2 Matches",profile.matches,2],["Erreiche 1 Sieg",profile.wins,1],["Erziele 4 Treffer",profile.tags||0,4]];
  const modeButtons=[["Solo","🟡"],["Duo","🟢"],["Squad","🔴"]].map(([m,icon])=>
    '<button class="mode-play mode-'+m.toLowerCase()+'" data-quick="'+m+'"><span>'+icon+'</span>'+m+' <b>▶</b></button>').join("");
  const operator=item(profile.equipped.Operator)||item("default");
  const banner=item(profile.equipped.Banner);
  return '<section class="battle-lobby"><div class="lobby-showcase">'+(banner?'<img class="lobby-banner-art" alt="" src="/assets/'+encodeURIComponent(banner.image)+'">':"")+'<div><span class="eyebrow">VECTOR / OPERATOR</span><h2>'+esc(operator.name)+'</h2><p>Level '+profile.level+' · '+esc(operator.rarity)+'</p><button class="secondary" data-go="locker">Spind öffnen</button></div>'+previewBlock(operator)+'</div><div class="battle-modes">'+modeButtons+
    '<button class="lobby-shortcut" data-dialog="party" title="Party">👥</button><button class="lobby-shortcut" data-go="shop" title="Shop">🎁</button>'+
    '<button class="lobby-shortcut" data-dialog="difficulty" title="Schwierigkeit">⚙</button></div>'+
    (p.queued?'<div class="queue-banner">Matchsuche läuft … '+button("Abbrechen","cancel","","secondary")+'</div>':"")+
    '<div class="battle-panels">'+
    '<article class="battle-panel challenges"><h2><span>🏅</span> Herausforderungen</h2><div class="panel-content">'+
      challenges.map(([label,n,max])=>'<div class="challenge"><strong>'+label+'</strong><small>'+Math.min(n,max)+' / '+max+'</small><div class="progress-track"><i style="width:'+Math.min(100,n/max*100)+'%"></i></div></div>').join("")+
      '</div><button class="panel-link" data-go="career">Karriere ansehen →</button></article>'+
    '<article class="battle-panel rewards"><h2><span>🎁</span> Belohnungen</h2><div class="reward-art">🎁</div><p>Entdecke die heutige Sammlung im Shop.</p><button class="panel-link" data-go="shop">Zum Shop →</button></article>'+
    '<article class="battle-panel season"><h2><span>🏆</span> Saison</h2><div class="panel-content"><p>Deine Karriere</p>'+
      [["Matches",profile.matches],["Siege",profile.wins],["Treffer",profile.tags||0]].map(([k,v])=>'<div class="season-row"><span>'+k+'</span><b>'+v+'</b></div>').join("")+
      '</div><button class="panel-link" data-go="career">Statistik →</button></article>'+
    '<article class="battle-panel event"><h2><span>⚡</span> Spielmodus</h2><div class="reward-art">🧟</div><p>Zombie-Modus mit zusätzlichen Gegnerwellen.</p>'+
      '<button class="panel-link" data-quick="Zombies">Zombies spielen ▶</button></article></div>'+
    '<div class="lobby-party"><span>👥 '+p.members.length+'/4 · '+p.members.map(m=>esc(m.name)+(m.ready?" ✓":"")).join(", ")+'</span>'+
    '<div class="actions">'+(data.role!=="player"?button("Dev-Training","dev_start"):"")+button(p.members.find(m=>m.id===data.id)?.ready?"Nicht bereit":"Bereit","ready")+'<button data-dialog="party">Einladen</button><button data-dialog="map">Karte · '+esc(p.map)+'</button>'+
    '<button data-dialog="difficulty">'+(p.difficulty==="Casual"?"Entspannt":"Standard")+'</button></div></div></section>';
}
function locker(){
  const cats=["Alle","Operator","Banner","Charm","Spray","Emote","WeaponSkin"];
  const list=data.items.filter(i=>data.profile.owned.includes(i.id)&&(category==="Alle"||i.slot===category));
  if(!list.some(i=>i.id===selected))selected=list[0]?.id||"";
  const chosen=item(selected);
  return menuHead("Sammlung","Spind","Deine Skins und Ausrüstung","🎨","locker")+
    '<div class="menu-caption">'+data.profile.owned.length+' Gegenstände in deiner Sammlung</div>'+
    '<div class="locker-layout"><div class="stage">'+previewBlock(chosen)+'<span class="tag stage-label">2D / Ziehen zum Drehen</span></div>'+
    '<div><div class="chips">'+cats.map(c=>'<button class="chip '+(category===c?"active":"")+'" data-cat="'+c+'">'+c+'</button>').join("")+'</div>'+
    '<div class="items">'+(list.length?list.map(i=>tile(i)).join(""):'<p class="subtle">Keine Gegenstände in dieser Kategorie.</p>')+'</div>'+
    (chosen?'<div class="detail"><span class="eyebrow" style="color:'+rarity[chosen.rarity]+'">'+esc(chosen.rarity)+'</span><h3>'+esc(chosen.name)+'</h3><div class="actions">'+button(data.profile.equipped[chosen.slot]===chosen.id?"Ausgerüstet":"Ausrüsten","equip",chosen.id,"primary")+'<button class="secondary" data-inspect="'+chosen.id+'">Inspect</button></div></div>':"")+'</div></div>';
}
function tile(i){
  return '<button class="item '+(selected===i.id?"active":"")+'" style="--rarity:'+rarity[i.rarity]+'" data-item="'+i.id+'"><span class="item-art"><img alt="" src="/assets/'+encodeURIComponent(i.image)+'"></span><small>'+esc(i.rarity)+'</small><strong>'+esc(i.name)+'</strong><span class="subtle">'+esc(i.slot)+'</span></button>';
}
function shop(){
  const daily=data.shop.map(item).filter(i=>i&&i.price>0);
  const bundle=daily.slice(0,2).filter(i=>!data.profile.owned.includes(i.id));
  const price=Math.round(bundle.reduce((s,i)=>s+i.price,0)*.85);
  return menuHead("Tägliche Rotation","Item-Shop","Entdecke die heutigen Angebote","🎁","shop")+
    '<div class="items menu-items">'+daily.map(i=>tile(i)).join("")+'</div>'+
    (daily.some(i=>i.id===selected)?'<div class="detail"><span class="eyebrow" style="color:'+rarity[item(selected).rarity]+'">'+esc(item(selected).rarity)+'</span><h3>'+esc(item(selected).name)+'</h3><div class="actions">'+
      (data.profile.owned.includes(selected)?button("Ausrüsten","equip",selected,"primary"):'<button class="primary" data-buy="'+selected+'">Kaufen · '+item(selected).price+' Credits</button>')+
      '<button class="secondary" data-inspect="'+selected+'">Vorschau</button></div></div>':'<p class="hint">Wähle einen Gegenstand für Details.</p>')+
    '<div class="section-head"><h2>Featured Bundle</h2></div><article class="card"><h3>Daily Collection</h3><p>'+bundle.map(i=>esc(i.name)).join(" + ")+(bundle.length?" · 15 % Rabatt":" · Bereits vollständig")+'</p><div class="actions">'+
    (bundle.length?'<button class="primary" data-bundle="1">Bundle · '+price+' Credits</button>':"")+'</div></article>';
}
function career(){
  const p=data.profile;
  return menuHead("Spielerstatistik","Karriere","Dein Fortschritt auf einen Blick","🏆","career")+
    '<div class="menu-stat-grid">'+
    [["🎮","Matches",p.matches],["🏆","Siege",p.wins],["✦","Treffer",p.tags||0],["🎨","Sammlung",p.owned.length]].map(([icon,k,v])=>
      '<article class="menu-stat"><span class="stat-icon">'+icon+'</span><div><small>'+k+'</small><strong>'+v+'</strong></div></article>').join("")+'</div>'+
    '<article class="menu-panel"><h3>Level '+p.level+'</h3><p>Dein Level steigt durch gespielte Matches und Treffer.</p></article>';
}
function menuHead(kicker,title,desc,icon,theme){
  return '<section class="menu-heading theme-'+theme+'"><div><span class="menu-kicker">'+esc(kicker)+'</span><h2>'+esc(title)+'</h2><p>'+esc(desc)+'</p></div><span class="menu-heading-icon" aria-hidden="true">'+icon+'</span></section>';
}
function profilePage(){
  const p=data.profile,op=item(p.equipped.Operator)||item("default");
  return menuHead("Spielerkarte","Profil","Konto und ausgerüsteter Operator","👤","profile")+
    '<div class="menu-columns"><article class="menu-panel profile-card">'+previewBlock(op)+'</article>'+
    '<article class="menu-panel"><span class="menu-kicker">Level '+p.level+'</span><h3>'+esc(p.name)+'</h3>'+
    '<p>'+esc(op.name)+' · '+esc(data.role)+'</p><div class="actions"><button class="primary" data-page-action="profile">Profil verwalten</button>'+
    '<button class="secondary" data-go="locker">Spind öffnen</button></div></article></div>';
}
function friendsPage(){
  const p=data.party;
  return menuHead("Team","Freunde","Party erstellen und Spieler einladen","👥","friends")+
    '<div class="menu-columns"><article class="menu-panel"><span class="menu-kicker">Dein Spielercode</span><h3 class="party-code">'+esc(data.id)+'</h3>'+
    '<p>Teile den Code mit Spielern auf diesem Server.</p><label>Spielercode<input class="field" id="pageInviteCode" maxlength="6" placeholder="ABC123"></label>'+
    '<button class="primary" data-page-action="invite">Einladen</button></article>'+
    '<article class="menu-panel"><span class="menu-kicker">Party</span><h3>'+p.members.length+' / 4 Spieler</h3>'+
    p.members.map(m=>'<div class="member"><strong>'+esc(m.name)+'</strong><span class="ready">'+(m.ready?"Bereit":"In Lobby")+'</span></div>').join("")+
    (data.invite?'<div class="actions">'+button("Einladung annehmen","accept","","primary")+'</div>':"")+
    '<div class="actions">'+button("Party verlassen","leave")+'</div></article></div>';
}
function render(){
  if(!data)return;
  document.body.classList.toggle("in-match",view==="game");
  document.body.classList.toggle("lobby-view",view!=="game");
  document.body.classList.toggle("menu-view",!["game","lobby"].includes(view));
  if(view!=="game")document.body.classList.remove("deploying");
  document.querySelectorAll(".nav").forEach(b=>b.classList.toggle("active",b.dataset.view===view));
  $("#credits").textContent=data.profile.credits.toLocaleString("de-DE");
  $("#username").textContent=data.profile.name;
  $("#connection").textContent="Online · "+data.online+" Spieler";
  if(view==="game"){renderGame();return}
  if(game){game.stop();game=null;roomId=null}
  $("#main").innerHTML= view==="lobby"?renderLobby():view==="locker"?locker():view==="shop"?shop():view==="profile"?profilePage():view==="friends"?friendsPage():career();
  if(view==="shop"&&data.room)$("#main").insertAdjacentHTML("afterbegin",'<div class="actions" style="margin:0 0 18px">'+navButton("← Zurück zum Match","game")+'</div>');
  previews($("#main"));
}
let invSig="",sorting=false,firstSwap=null,dragSlot=null;
const kindNames={pulse:"Impuls",prism:"Prisma",wave:"Welle",scar:"Goldene SCAR",pump:"Pumpgun",burst:"Burst",guard:"Schild",focus:"Fokus",med:"Medkit",cell:"Energie",armor:"Schildzelle",small:"Kleiner Schildtrank",bigshield:"Großer Schildtrank"};
const emitterKinds={has:k=>!!weaponDefs[k]};
function itemName(k){return weaponDefs[k]?.name||ammoDefs[k]?.name||kindNames[k]||"Leer"}
function heldKind(){
  const me=data?.room?.actors.find(a=>a.id===data.id);
  return (me?.inv[activeSlot-1]||"").split("@")[0];
}
function selectSlot(n){
  if(n<1||n>5)return;
  if(n!==activeSlot){
    if(data?.room?.actors.find(a=>a.id===data.id)?.channel)useSlot(20);
    lastSlot=activeSlot;activeSlot=n
  }
  updateHUD();
}
function slotArt(kind){
  if(!kind)return "";
  if(weaponDefs[kind])return '<img class="weapon-art" draggable="false" src="/assets/'+encodeURIComponent(weaponDefs[kind].image)+'" alt="">';
  if(ammoDefs[kind])return '<span class="ammo-art" style="color:'+esc(ammoDefs[kind].color)+'">▥</span>';
  const shape= kind==="scar"?'<path d="M3 17 12 9 29 9 33 16 28 24 11 26Z" fill="#fbbf24"/><circle cx="23" cy="16" r="5" fill="#8de5ef"/>':
    kind==="pump"?'<path d="M3 20 9 13 27 10 33 16 29 23 8 26Z"/><circle cx="13" cy="19" r="4" fill="#b9e8ef"/>':
    kind==="prism"?'<path d="M5 19 13 5 27 7 31 17 20 29 8 26Z"/><path d="m13 5 5 14 2 10M18 19 31 17" fill="none"/>':
    kind==="wave"?'<circle cx="18" cy="18" r="13"/><circle cx="18" cy="18" r="7" fill="#355b57"/><circle cx="18" cy="18" r="3" fill="#d9ffff"/>':
    emitterKinds.has(kind)?'<path d="M4 19 9 10 23 7 32 13 31 23 22 28 7 27Z"/><circle cx="23" cy="17" r="6" fill="#68d9e8"/><circle cx="21" cy="15" r="2" fill="#efffff"/>':
    ["small","bigshield","med","cell","armor"].includes(kind)?'<circle cx="18" cy="22" r="11"/><path d="M12 5h12v5H12Z" fill="#e7d6a5"/><path d="M10 19q2-6 7-6" fill="none" stroke="#fff"/>':
    '<path d="m18 4 13 13-13 15L5 17Z"/>';
  return '<svg viewBox="0 0 36 36" aria-hidden="true" fill="currentColor" stroke="#344638" stroke-width="2.3" stroke-linejoin="round">'+shape+'</svg>';
}
function hotbarHTML(inv,counts=[]){
  return inv.map((entry,i)=>{
    const [kind,grade]=(entry||"").split("@");
    return '<button class="slot '+(activeSlot===i+1?"active":"")+'" draggable="'+!!kind+'" data-slot="'+(i+1)+'" data-index="'+i+'" aria-label="'+esc(kind?itemName(kind):"Leerer Slot")+'" style="--slot-color:'+(lootColors[grade||"Common"]||"#a6aeb9")+'"><b>'+(i+1)+'</b><span class="slot-icon">'+slotArt(kind)+'</span>'+
      ((weaponDefs[kind]||ammoDefs[kind])?'<span class="slot-count">'+(counts[i]||0)+'</span>':"")+'<span class="slot-name">'+esc(itemName(kind))+'</span></button>';
  }).join("");
}
function renderGame(){
  const r=data.room;if(!r)return;
  if(game&&roomId===r.id&&$("#arena")){updateHUD();return}
  if(game)game.stop();
  roomId=r.id;invSig="";
  $("#main").innerHTML='<div class="game-head"><div class="game-tools">'+
    '<button class="secondary" id="pauseBtn" title="Menü" aria-label="Menü">☰</button><button class="secondary" data-dialog="controls" title="Steuerung" aria-label="Steuerung">?</button>'+
    '<button class="secondary" id="mapBtn" title="Karte" aria-label="Karte">▧</button><button class="secondary" data-fullscreen aria-label="Vollbild" title="Vollbild">⛶</button></div>'+
    '<span class="tag" id="phase"></span><span class="clock" id="timer"></span><div class="scoreboard"><span class="score-a" id="remaining"></span><span class="subtle" id="remainingLabel">ÜBERLEBENDE</span></div></div>'+
    '<div class="game-wrap"><canvas id="arena" aria-label="Battle-Royale-Arena"></canvas></div>'+
    '<div class="near-prompt" id="nearPrompt" hidden></div>'+
    '<div class="deploy-panel" id="deployPanel"><span class="eyebrow" id="deployLabel"></span><h2 id="deployTitle"></h2><p id="deployHint"></p><button class="primary" id="deployAction"></button></div>'+
    '<div class="altitude-hud" id="altitudeHud" hidden><strong id="altitudeText"></strong><div class="meter"><i id="altitudeBar"></i></div></div>'+
    '<div class="result-overlay" id="resultOverlay" hidden><div class="result-card"><div class="result-icon" id="resultIcon"></div><span class="eyebrow">Match-Ergebnis</span><h2 id="resultTitle"></h2><p id="resultStats"></p><button class="primary" id="resultExit">Zur Lobby</button></div></div>'+
    '<div class="channel-hud" id="channelHud" hidden><div class="drink-ring" id="drinkRing"><span id="channelCount"></span></div><strong id="channelText"></strong><small>Stehen bleiben</small></div>'+
    '<div class="hud-row"><div class="vitals">'+
    '<div class="vital-track shield-track" title="Schild"><i id="shieldBar"></i><span id="shieldText"></span></div>'+
    '<div class="vital-track hp-track" title="Leben"><i id="hpBar"></i><span id="hpText"></span></div>'+
    '<div class="vital-track energy-track" id="energyTrack" title="Energie" hidden><i id="energyBar"></i><span id="energyText"></span></div></div>'+
    '<div><div class="ammo-hud" id="ammoHud" hidden></div><div class="slots" id="hotbar"></div><div class="actions" style="margin-top:7px">'+
    '<button class="secondary" data-action="6">E · Interagieren</button><button class="secondary" id="useBtn">Benutzen</button>'+
    '<button class="secondary" id="sortBtn">Slots sortieren</button>'+
    '<button class="secondary" id="weaponInfoBtn">I · Waffeninfo</button><button class="secondary" id="reloadBtn">R · Nachladen</button>'+
    (data.profile.equipped.Emote?'<button class="secondary" data-action="12">T · Emote</button>':"")+
    (data.profile.equipped.Spray?'<button class="secondary" data-action="13">Y · Spray</button>':"")+'</div></div></div>'+
    '<div class="touchpad"><button class="up" data-dir="up">▲</button><button class="left" data-dir="left">◀</button><button data-dir="down">▼</button><button data-dir="right">▶</button></div>'+
    '<p class="hint">WASD · Bewegung · Maus · Zielen · Linksklick · Benutzen · E · Interagieren · 1–5 · Auswählen · X · Ablegen · F · Untersuchen</p>'+
    '<div class="detail"><span class="eyebrow">Match Feed</span><p id="feed">Sammle Beute und bleibe in der Zone.</p></div>';
  game=new ArenaView($("#arena"),data.id);game.update(r);updateHUD();bindTouch();
  $("#arena").onpointermove=e=>{pointer=[e.clientX,e.clientY]};
  $("#arena").onpointerdown=e=>{
    if(e.button!==0)return;
    pointer=[e.clientX,e.clientY];
    const p=game.worldAt(e.clientX,e.clientY),me=data.room.actors.find(a=>a.id===data.id);
    const crate=p&&data.room.loot.find(l=>l.kind==="crate"&&Math.hypot(l.x-p[0],l.y-p[1])<20&&Math.hypot(l.x-me.x,l.y-me.y)<48);
    if(crate){useSlot(6);return}
    fireHeld=e.pointerType==="mouse";lastFire=performance.now();useSlot(activeSlot);
  };
  $("#useBtn").onclick=()=>useSlot(activeSlot);
  $("#weaponInfoBtn").onclick=weaponInfo;
  $("#reloadBtn").onclick=()=>useSlot(0);
  $("#resultExit").onclick=()=>cmd("exit");
  $("#sortBtn").onclick=()=>{sorting=!sorting;firstSwap=null;$("#sortBtn").textContent=sorting?"Slot wählen …":"Slots sortieren"};
  $("#mapBtn").onclick=showMap;
  $("#pauseBtn").onclick=pauseMenu;
  $("#deployAction").onclick=()=>{
    const me=data.room.actors.find(a=>a.id===data.id);
    if(me?.drop==="aboard")useSlot(14);
    else if(me?.drop==="freefall")useSlot(15);
  };
  $("#hotbar").onwheel=e=>{
    e.preventDefault();selectSlot((activeSlot-1+(e.deltaY>0?1:4))%5+1);
  };
  $("#arena").addEventListener("wheel",e=>{
    e.preventDefault();selectSlot((activeSlot-1+(e.deltaY>0?1:4))%5+1);
  },{passive:false});
  $("#hotbar").ondragstart=e=>{const b=e.target.closest("[data-index]");if(b&&data.room.actors.find(a=>a.id===data.id)?.inv[Number(b.dataset.index)]){dragSlot=Number(b.dataset.index);e.dataTransfer.setData("text/plain",String(dragSlot))}else e.preventDefault()};
  $("#hotbar").ondragend=()=>{dragSlot=null};
  $("#hotbar").ondragover=e=>e.preventDefault();
  $("#hotbar").ondrop=e=>{e.preventDefault();const b=e.target.closest("[data-index]");if(b&&dragSlot!==null){cmd("swap",dragSlot+","+b.dataset.index);dragSlot=null}};
}
function updateHUD(){
  const r=data.room;if(!r||!game)return;
  game.update(r);
  $("#remaining").textContent=r.mode==="Horde"?"Welle "+r.wave:r.remaining;
  $("#remainingLabel").textContent=r.phase==="staging"?"SPIELER":r.mode==="Horde"?"HORDE":"ÜBERLEBENDE";
  $("#phase").textContent=({staging:"Spawn-Insel",flight:"Flugroute",play:r.mode==="Horde"?"Kern "+Math.max(0,Math.ceil(r.base.hp))+"/"+r.base.max_hp:
    r.shrink_in>0?"Zone in "+Math.ceil(r.shrink_in)+"s":"Zone schrumpft",results:"Ergebnis"})[r.phase];
  const sec=Math.ceil(r.time);$("#timer").textContent=String(Math.floor(sec/60)).padStart(2,"0")+":"+String(sec%60).padStart(2,"0");
  const a=r.actors.find(x=>x.id===data.id);if(!a)return;
  if(r.phase==="flight"&&a.drop==="landed"){
    $("#phase").textContent="Zone in "+Math.ceil(r.shrink_in)+"s";
    const remaining=Math.ceil(240+r.time);
    $("#timer").textContent=String(Math.floor(remaining/60)).padStart(2,"0")+":"+String(remaining%60).padStart(2,"0");
  }
  $("#resultOverlay").hidden=r.phase!=="results";
  if(r.phase==="results"){
    const won=r.winner!==null&&r.winner===a.team;
    $("#resultIcon").textContent=won?"🏆":"🏁";
    $("#resultTitle").textContent=won?"Sieg!":"Runde beendet";
    $("#resultStats").textContent=a.tags+" Eliminierungen · "+a.score+" Punkte";
  }
  const near=r.loot.filter(l=>Math.hypot(l.x-a.x,l.y-a.y)<48).sort((l,m)=>Math.hypot(l.x-a.x,l.y-a.y)-Math.hypot(m.x-a.x,m.y-a.y))[0];
  $("#nearPrompt").hidden=!near||!["flight","play"].includes(r.phase)||a.drop!=="landed";
  if(near){
    const name=near.kind==="crate"?"Kiste öffnen":itemName(near.kind)+" aufnehmen";
    $("#nearPrompt").textContent="E · "+name+" · "+near.rarity+(near.kind!=="crate"?" → freier Slot":"");
    $("#nearPrompt").style.borderColor=lootColors[near.rarity]||"#a6aeb9";
  }
  $("#channelHud").hidden=!a.channel;
  if(a.channel){
    $("#channelText").textContent=kindNames[a.channel.kind]||"Trank";
    $("#channelCount").textContent=Math.ceil(a.channel.left);
    $("#drinkRing").style.setProperty("--progress",(100*a.channel.left/a.channel.duration)+"%");
  }
  const deploying=r.phase==="staging"||["aboard","freefall","glide"].includes(a.drop);
  $("#altitudeHud").hidden=!["freefall","glide"].includes(a.drop);
  if(["freefall","glide"].includes(a.drop)){
    const height=a.altitude??0,eta=a.land_in??0;
    $("#altitudeText").textContent=Math.round(height)+" m · Landung in "+eta.toFixed(1)+" s";
    $("#altitudeBar").style.width=Math.max(0,Math.min(100,height/1000*100))+"%";
  }
  document.body.classList.toggle("deploying",deploying);
  document.body.classList.toggle("stage-scene",r.phase==="staging");
  $("#deployPanel").hidden=!deploying;
  if(deploying){
    const state=r.phase==="staging"?"staging":a.drop;
    const labels={
      staging:["SPAWN-INSEL","Match startet in "+Math.ceil(r.time)+"s","Spieler und Bots laden ein. Nach dem Countdown schließt die Lobby.",""],
      aboard:["FLUGROUTE","Bereit zum Absprung?","Wähle deinen Absprungpunkt entlang der Route.","Abspringen · Leertaste"],
      freefall:["FREIER FALL","Fallschirm öffnen","Mit WASD steuerst du deine Landung.","Fallschirm öffnen · Leertaste"],
      glide:["GLEITFLUG","Landung vorbereiten","Steuere mit WASD zu deinem Ziel.",""]
    };
    const l=labels[state]||labels.glide;
    $("#deployLabel").textContent=l[0];$("#deployTitle").textContent=l[1];$("#deployHint").textContent=l[2];
    $("#deployAction").textContent=l[3];$("#deployAction").hidden=!l[3];
    $("#deployAction").disabled=state==="freefall"&&a.air_time<.5;
  }
  for(const [k,max] of [["hp",100],["shield",100],["energy",100]]){
    const val=Math.max(0,Math.ceil(a[k]));$("#"+k+"Text").textContent=val+" / "+max;
    $("#"+k+"Bar").style.width=(val/max*100)+"%";
  }
  $("#energyTrack").hidden=a.energy>=100;
  const sig=JSON.stringify([a.inv,a.counts]);
  if(sig!==invSig&&!Number.isInteger(dragSlot)){invSig=sig;$("#hotbar").innerHTML=hotbarHTML(a.inv,a.counts)}
  const held=(a.inv[activeSlot-1]||"").split("@")[0],w=weaponDefs[held];
  $("#ammoHud").hidden=!w;
  if(w){
    const reserve=a.inv.reduce((n,v,i)=>n+((v||"").split("@")[0]===w.ammo?(a.counts[i]||0):0),0);
    $("#ammoHud").textContent=w.name+" · "+a.counts[activeSlot-1]+" / "+reserve+(a.reload_left>0?" · Lädt "+a.reload_left.toFixed(1)+"s":"");
  }
  document.querySelectorAll("[data-slot]").forEach(b=>{
    b.classList.toggle("active",Number(b.dataset.slot)===activeSlot);
    b.title=itemName((a.inv[Number(b.dataset.slot)-1]||"").split("@")[0]);
  });
  const e=[...r.events].reverse().find(x=>x.text);
  const state=r.phase==="results"?(r.winner===null?"Match beendet":r.winner===a.team?"Sieg!":"Squad ausgeschieden"):
    !a.alive?"Zuschauermodus":a.down?"Am Boden · Team kann dich retten":null;
  $("#feed").textContent=state||(e?.text)||"In der Zone bleiben · Kisten öffnen und Beute sammeln";
  if(modal.open&&$("#fullMap"))drawFullMap();
}
function showMap(){
  if(!data?.room)return;
  dialog('<h2>Übersichtskarte</h2><canvas id="fullMap" width="640" height="400" style="width:100%;margin-top:12px"></canvas><p class="hint">Weiß · Position &nbsp; Violett · sichere Zone</p>');
  drawFullMap();
}
function pauseMenu(){
  dialog('<h2>Spielmenü</h2><p class="subtle">Das Match läuft während des Menüs weiter.</p><div class="actions">'+
    '<button class="primary" id="resumeBtn">Weiterspielen</button><button class="secondary" id="leaveBtn">Match verlassen</button>'+
    '<button class="secondary" data-fullscreen>Vollbild</button>'+
    (data?.dev_items?'<button class="secondary" data-dialog="dev">Dev-Menü</button>':"")+'</div>');
  $("#resumeBtn").onclick=()=>modal.close();
  $("#leaveBtn").onclick=()=>dialog('<h2>Match verlassen?</h2><p class="subtle">Deine aktuelle Runde wird beendet.</p><div class="actions">'+button("Verlassen","exit","","primary")+'</div>');
}
function drawFullMap(){
  const c=$("#fullMap")?.getContext("2d"),r=data?.room;if(!c||!r)return;
  c.setTransform(.4,0,0,.4,0,0);c.fillStyle="#304e47";c.fillRect(0,0,1600,1000);
  c.fillStyle="#7e8e8d";for(const [x,y,w,h] of r.walls)c.fillRect(x,y,w,h);
  if(r.mode!=="Horde"){c.strokeStyle="#c4a4ff";c.lineWidth=7;c.beginPath();c.arc(800,500,r.radius,0,Math.PI*2);c.stroke()}
  const me=r.actors.find(a=>a.id===data.id);
  for(const a of r.actors)if(a.alive&&me&&a.team===me.team){
    c.fillStyle=a.id===data.id?"#fff":"#38bdf8";c.beginPath();c.arc(a.x,a.y,15,0,Math.PI*2);c.fill();
  }
}
function apply(d){
  const oldRoom=data?.room?.id;
  if(d.room&&oldRoom===d.room.id){
    if(!d.room.walls)d.room.walls=data.room.walls;
    const merged=new Map([...data.room.events,...d.room.events].map(e=>[e.id,e]));
    d.room.events=[...merged.values()].slice(-50);
  }
  const oldInvite=data?.invite;
  data=d;seq=Math.max(seq,d.seq||0);
  if(d.invite&&d.invite!==oldInvite)toast("Party-Einladung von "+d.invite);
  pending=pending.filter(e=>e.seq>d.seq);
  if(d.room&&!oldRoom){view="game";if(modal.open)modal.close();lastSig=""}
  if(!d.room&&oldRoom){view="lobby";toast("Zurück in der Lobby");lastSig=""}
  if(d.room&&view==="shop"&&d.room.phase!=="buy"){view="game";lastSig=""}
  const sig=JSON.stringify([view,d.profile,d.party,d.shop,d.online,d.invite]);
  if(sig!==lastSig){lastSig=sig;render()}else if(view==="game")updateHUD();
}
function go(v){
  if(data?.room&&v!=="game"&&!(v==="shop"&&data.room.phase==="buy")){toast("Match läuft");return}
  view=v;if(v==="shop")selected=data.shop[1];if(v==="locker")selected=data.profile.equipped.Operator||"default";
  lastSig="";render();
}
function useSlot(n){
  const me=data?.room?.actors.find(a=>a.id===data.id);
  if(!data?.room||!(data.room.phase==="play"||(data.room.phase==="flight"&&(me?.drop==="landed"||n>=14))))return;
  if(n>0&&n<=5){if(n!==activeSlot){lastSlot=activeSlot;activeSlot=n}}
  if(pending.length<20)pending.push({seq:++seq,slot:n,...([0,6].includes(n)?{index:activeSlot-1}:{})});
  updateHUD();
}
function dropSelected(){
  dropIndex(activeSlot-1);
}
function dropIndex(index){
  const me=data?.room?.actors.find(a=>a.id===data.id);
  if(!data?.room||!["flight","play"].includes(data.room.phase)||me?.drop!=="landed")return;
  if(pending.length<20)pending.push({seq:++seq,slot:19,index});
}
function bindTouch(){
  document.querySelectorAll("[data-dir]").forEach(b=>{
    const set=()=>{moveTouch=({up:[0,-1],down:[0,1],left:[-1,0],right:[1,0]})[b.dataset.dir]};
    b.onpointerdown=e=>{e.preventDefault();b.setPointerCapture(e.pointerId);set()};
    b.onpointerup=b.onpointercancel=()=>{moveTouch=[0,0]};
  });
}
function help(){
  dialog('<h2>Steuerung</h2><ul class="list-clean"><li>WASD / Pfeile · Bewegung</li><li>Maus · Zielen</li><li>Linke Maustaste · Ausgewählten Gegenstand benutzen</li><li>1–5 / Mausrad · Slot auswählen</li><li>E · Kisten öffnen, Beute aufnehmen, Türen öffnen</li><li>X · Gegenstand ablegen</li><li>R · Nachladen · I · Waffeninfo</li><li>Q · Letzter Slot · F · Inventar untersuchen</li><li>Leertaste · Abspringen / Fallschirm öffnen</li><li>M · Karte · Esc · Menü</li></ul><p class="subtle">Kleine Schildtränke geben nach 2 Sekunden 25 Schild bis maximal 50. Große Schildtränke geben nach 5 Sekunden 50 Schild bis maximal 100. Bewegung oder Treffer unterbrechen die Nutzung.</p>');
}
function weaponInfo(){
  const a=data?.room?.actors.find(x=>x.id===data.id),kind=(a?.inv[activeSlot-1]||"").split("@")[0],w=weaponDefs[kind];
  if(!w){dialog('<h2>Waffeninfo</h2><p>Wähle zuerst eine Waffe im Inventar aus.</p>');return}
  const reserve=a.inv.reduce((n,v,i)=>n+((v||"").split("@")[0]===w.ammo?(a.counts[i]||0):0),0),left=a.counts[activeSlot-1]||0;
  dialog('<h2>'+esc(w.name)+'</h2><div class="weapon-info-art" style="--slot-color:'+(lootColors[w.rarity]||"#a6aeb9")+'"><img src="/assets/'+encodeURIComponent(w.image)+'" alt=""></div>'+
    '<ul class="list-clean">'+[["Seltenheit",w.rarity],["Magazin",left+" / "+w.mag],["Reserve",reserve],["Munition",ammoDefs[w.ammo]?.name||w.ammo],
      ["Nachladezeit",w.reload+" s"],["Spielschaden",w.damage],["Schussintervall",w.interval+" s"]].map(([k,v])=>'<li><strong>'+esc(k)+'</strong> · '+esc(v)+'</li>').join("")+'</ul>');
}
function inspect(id){
  if(!id&&data?.room){
    const a=data.room.actors.find(x=>x.id===data.id);
    const descriptions={small:"2 s · +25 Schild · maximal 50",bigshield:"5 s · +50 Schild · maximal 100",
      med:"3 s · +45 HP",cell:"2 s · +50 Energie",pulse:"Ein gerichteter Energieimpuls",
      prism:"Drei aufgefächerte Energieimpulse",wave:"Breiter Energieimpuls",dash:"Kurzer Geschwindigkeitsschub",guard:"Zeitweiliger Schutz",focus:"Verstärkt Energieimpulse"};
    dialog('<span class="menu-kicker">Ausrüstung</span><h2>Inventar</h2><div class="inventory-grid">'+(a?.inv||[]).map((v,i)=>{
      const [kind,grade]=(v||"").split("@");
      return '<button class="inventory-card '+(activeSlot===i+1?"selected":"")+'" data-inventory-slot="'+(i+1)+'" style="--slot-color:'+(lootColors[grade]||"#a6aeb9")+'">'+
        '<b>Slot '+(i+1)+'</b><span class="inventory-art">'+slotArt(kind)+'</span><strong>'+esc(itemName(kind))+'</strong>'+
        '<small>'+esc(kind?(grade||"Common"):"Frei")+(weaponDefs[kind]?" · "+(a.counts[i]||0)+" im Magazin":"")+'</small>'+
        (descriptions[kind]?'<small>'+esc(descriptions[kind])+'</small>':"")+'</button>'
    }).join("")+'</div><p class="hint">Slot auswählen oder das Inventar unten im Spiel per Ziehen sortieren.</p>');
    return;
  }
  const i=item(id)||item(data.profile.equipped.Operator);
  dialog('<span class="eyebrow">'+esc(i.rarity)+'</span><h2>'+esc(i.name)+'</h2><div class="stage" style="min-height:250px;height:300px">'+previewBlock(i)+'</div><p class="hint">Ausrüstungsvorschau · '+esc(i.slot)+'</p>');
}
function partyDialog(){
  dialog('<h2>Party einladen</h2><p class="subtle">Teile deinen Code mit anderen Spielern auf diesem Server.</p><div class="detail"><span class="eyebrow">Dein Code</span><h2>'+esc(data.id)+'</h2></div>'+
    '<label>Spielercode<input class="field" id="inviteCode" maxlength="6" placeholder="ABC123"></label><button class="primary" id="sendInvite">Einladen</button>'+
    (data.invite?'<div class="actions">'+button("Einladung von "+data.invite+" annehmen","accept")+'</div>':"")+
    '<div class="actions">'+button("Party verlassen","leave")+'</div>');
  $("#sendInvite").onclick=async()=>{if(await cmd("invite",$("#inviteCode").value.trim().toUpperCase()))modal.close()};
}
function setupDialog(kind){
  const choices=kind==="difficulty"?[["Casual","Langsamere Bots, 25 Sekunden Schutz vor Bots und längere Zonenpause"],["Standard","Schnellere Bots und weniger Startschutz"]]:
    kind==="map"?[["Foundry","Industriegebäude und Straßen"],["Relay","Andere Gebäude- und Deckungspositionen"]]:
    [["Solo","Jeder für sich"],["Duo","Teams mit zwei Spielern"],["Squad","Teams mit vier Spielern"],["Zombies","Squads und zusätzliche Horde"]];
  dialog('<h2>'+(kind==="difficulty"?"Schwierigkeit wählen":kind==="map"?"Karte wählen":"Modus wählen")+'</h2><div class="list-clean">'+
    choices.map(([v,desc])=>'<div class="member"><span><strong>'+esc(v)+'</strong><br><small class="subtle">'+esc(desc)+'</small></span><button class="secondary" data-choice="'+kind+'" data-value="'+v+'">Wählen</button></div>').join("")+'</div>');
}
function profileDialog(){
  dialog('<h2>Spielerprofil</h2><label>Spielername<input class="field" id="nameField" maxlength="18" value="'+esc(data.profile.name)+'"></label>'+
    '<button class="primary" id="saveName">Speichern</button><div class="detail"><span class="eyebrow">Level '+data.profile.level+' · '+esc(data.role)+'</span><p class="subtle">Mit einem Konto bleibt dein Fortschritt auf anderen Geräten erhalten.</p><div class="actions"><button id="accountBtn" class="secondary">Konto anmelden</button>'+
    (localStorage.getItem("vector-account")?'<button id="logoutBtn" class="secondary">Abmelden</button>':"")+'</div></div>');
  $("#saveName").onclick=async()=>{if(await cmd("name",$("#nameField").value.trim()))modal.close()};
  $("#accountBtn").onclick=()=>authDialog();
  if($("#logoutBtn"))$("#logoutBtn").onclick=async()=>{
    try{await post("/api/auth/logout",{token})}catch{}
    localStorage.removeItem("vector-account");sessionStorage.removeItem("vector-token");
    const r=await post("/api/join",{});await switchSession(r.token);modal.close();toast("Abgemeldet");
  };
}
async function switchSession(t){
  token=t;sessionStorage.setItem("vector-token",t);data=null;seq=0;pending=[];view="lobby";lastSig="";
  apply(await post("/api/tick",{token,move:[0,0],actions:[]}));
}
function authDialog(register=false){
  dialog('<h2>'+(register?"Konto erstellen":"Anmelden")+'</h2><form id="authForm"><label>E-Mail<input class="field" id="authEmail" type="email" autocomplete="email" required></label>'+
    '<label>Passwort<input class="field" id="authPass" type="password" minlength="8" maxlength="128" autocomplete="'+(register?"new-password":"current-password")+'" required></label>'+
    '<div class="actions"><button class="primary" type="submit">'+(register?"Registrieren":"Anmelden")+'</button><button type="button" class="secondary" id="authSwitch">'+(register?"Schon ein Konto?":"Neues Konto")+'</button>'+
    '<button type="button" class="secondary" id="guestBtn">Als Gast spielen</button></div><p id="authError" role="alert"></p></form>');
  $("#authSwitch").onclick=()=>authDialog(!register);
  $("#guestBtn").onclick=()=>modal.close();
  $("#authForm").onsubmit=async e=>{
    e.preventDefault();const submit=e.target.querySelector("[type=submit]");submit.disabled=true;
    try{
      const r=await post("/api/auth/"+(register?"register":"login"),{email:$("#authEmail").value,password:$("#authPass").value});
      localStorage.setItem("vector-account",r.token);await switchSession(r.token);modal.close();toast("Konto verbunden");
    }catch(err){$("#authError").textContent=err.message;submit.disabled=false}
  };
}
function devMenu(){
  const entries=Object.entries(data?.dev_items||{});
  dialog('<h2>Entwicklertraining</h2><p class="subtle">Privater Testbereich mit unbeweglichen Zielen. Fortschritt wird hier nicht gewertet.</p>'+
    '<label>Gegenstand<select id="devItem" class="field">'+entries.map(([id,v])=>'<option value="'+esc(id)+'">'+esc(v[0])+'</option>').join("")+'</select></label>'+
    '<div class="actions"><button class="primary" id="devGive">Gegenstand geben</button><button class="secondary" id="devReset">Ziele zurücksetzen</button></div>');
  $("#devGive").onclick=async()=>{if(await cmd("dev_grant",$("#devItem").value))toast("Gegenstand hinzugefügt")};
  $("#devReset").onclick=async()=>{if(await cmd("dev_reset"))toast("Ziele zurückgesetzt")};
}
document.addEventListener("click",async e=>{
  const b=e.target.closest("button");if(!b||b.disabled)return;
  const d=b.dataset;
  if(d.inventorySlot){selectSlot(Number(d.inventorySlot));modal.close();return}
  if(d.pageAction==="profile"){profileDialog();return}
  if(d.pageAction==="invite"){if(await cmd("invite",$("#pageInviteCode").value.trim().toUpperCase()))toast("Einladung gesendet");return}
  if("fullscreen" in d){toggleFullscreen();return}
  if("profile" in d){if(data)profileDialog();return}
  if(d.quick){await startMatch(d.quick);return}
  if(d.view||d.go){go(d.view||d.go);return}
  if(d.cat){category=d.cat;selected="";render();return}
  if(d.item){selected=d.item;render();return}
  if(d.slot){
    if(sorting){const n=Number(d.slot)-1;if(firstSwap===null){firstSwap=n;toast("Zweiten Slot wählen")}else{await cmd("swap",firstSwap+","+n);firstSwap=null;sorting=false;$("#sortBtn").textContent="Slots sortieren"}}
    else selectSlot(Number(d.slot));return
  }
  if(d.action){useSlot(Number(d.action));if(modal.open)modal.close();return}
  if(d.inspect){inspect(d.inspect);return}
  if(d.dialog){if(d.dialog==="dev")devMenu();else if(d.dialog==="party")partyDialog();else if(["map","mode","difficulty"].includes(d.dialog))setupDialog(d.dialog);else help();return}
  if(d.choice){if(await cmd(d.choice,d.value))modal.close();return}
  if(d.cmd){const ok=await cmd(d.cmd,d.value);if(ok&&modal.open)modal.close();return}
  if(d.buy){const i=item(d.buy);dialog('<h2>'+esc(i.name)+' kaufen?</h2><p>'+i.price+' Credits werden abgezogen.</p><div class="actions">'+button("Kauf bestätigen","buy",i.id,"primary")+'</div>');return}
  if(d.bundle){dialog('<h2>Daily Collection</h2><p>Die verfügbaren Bundle-Items werden mit 15 % Rabatt gekauft.</p><div class="actions">'+button("Kauf bestätigen","bundle","","primary")+'</div>');return}
  if(d.start)await startMatch();
});
async function startMatch(mode){
  let p=data.party;
  if(p.leader!==data.id){toast("Der Party-Leader startet die Suche");return}
  if(p.queued){toast("Matchsuche läuft bereits");return}
  const wait=()=>new Promise(r=>setTimeout(r,190));
  if(mode&&p.mode!==mode){if(!await cmd("mode",mode))return;await wait();p=data.party}
  if(!p.members.find(m=>m.id===data.id)?.ready){if(!await cmd("ready"))return;await wait()}
  if(await cmd("queue"))toast("Matchsuche gestartet");
}
$(".brand").onclick=e=>{e.preventDefault();go("lobby")};
$("#helpBtn").onclick=help;$("#profileBtn").onclick=()=>{if(data)profileDialog()};
document.addEventListener("keydown",e=>{
  if(view==="game"&&(e.ctrlKey||e.metaKey)&&["s","p"].includes(e.key.toLowerCase())){e.preventDefault();return}
  if(modal.open||/INPUT|TEXTAREA|SELECT/.test(document.activeElement?.tagName))return;
  const k=e.key.toLowerCase();if(["arrowup","arrowdown","arrowleft","arrowright"," "].includes(k)&&view==="game")e.preventDefault();
  if(k==="escape"&&view==="game"){pauseMenu();return}
  keys.add(k);if(e.repeat)return;
  if(view==="game"){
    const me=data.room.actors.find(a=>a.id===data.id);
    if(k==="v"&&data.dev_items){devMenu();return}
    if(k===" "&&me?.drop==="aboard"){useSlot(14);return}
    if(k===" "&&me?.drop==="freefall"){useSlot(15);return}
    if(/^[1-5]$/.test(k))selectSlot(Number(k));
    else if(k===" ")useSlot(activeSlot);
    else if(k==="q")selectSlot(lastSlot);
    else if(k==="r")useSlot(0);
    else if(k==="e")useSlot(6);
    else if(k==="x")dropSelected();
    else if(k==="t")useSlot(12);
    else if(k==="y")useSlot(13);
    else if(k==="m")showMap();
    else if(k==="f")inspect();
    else if(k==="i")weaponInfo();
  }else if(k==="escape"&&data?.room&&view==="shop")go("game");
});
document.addEventListener("contextmenu",e=>{if(view==="game")e.preventDefault()});
document.addEventListener("auxclick",e=>{if(view==="game")e.preventDefault()});
window.addEventListener("pointerup",()=>{fireHeld=false});
window.addEventListener("pointercancel",()=>{fireHeld=false});
window.addEventListener("pointermove",e=>{if(view==="game"&&e.pointerType==="mouse")pointer=[e.clientX,e.clientY]});
document.addEventListener("dragover",e=>{if(dragSlot!==null)e.preventDefault()});
document.addEventListener("drop",e=>{
  if(dragSlot===null)return;
  e.preventDefault();
  if(!e.target.closest("#hotbar"))dropIndex(dragSlot);
  dragSlot=null;
});
async function toggleFullscreen(){
  try{
    if(document.fullscreenElement)await document.exitFullscreen();
    else if(document.documentElement.requestFullscreen)await document.documentElement.requestFullscreen();
    else toast("Vollbild wird von diesem Browser nicht unterstützt");
  }catch{toast("Vollbild konnte nicht aktiviert werden")}
}
document.addEventListener("keyup",e=>keys.delete(e.key.toLowerCase()));
window.addEventListener("blur",()=>{keys.clear();moveTouch=[0,0];fireHeld=false});
function movement(){
  if(view!=="game"||modal.open)return [0,0];
  let x=(keys.has("d")||keys.has("arrowright")?1:0)-(keys.has("a")||keys.has("arrowleft")?1:0)+moveTouch[0];
  let y=(keys.has("s")||keys.has("arrowdown")?1:0)-(keys.has("w")||keys.has("arrowup")?1:0)+moveTouch[1];
  const pad=navigator.getGamepads?.()[0];
  if(pad){
    if(Math.abs(pad.axes[0])>.15)x+=pad.axes[0];if(Math.abs(pad.axes[1])>.15)y+=pad.axes[1];
    [0,1,2,3,5].forEach((b,i)=>{if(pad.buttons[b]?.pressed&&!padPrev[b])selectSlot(i+1)});
    padPrev=pad.buttons.map(b=>b.pressed);
  }
  const n=Math.max(1,Math.hypot(x,y));return [x/n,y/n];
}
function menuPad(){
  const p=navigator.getGamepads?.()[0];if(!p||(view==="game"&&!modal.open))return;
  const list=[...(modal.open?modal:document).querySelectorAll("button:not(:disabled),input:not(:disabled)")].filter(e=>e.getClientRects().length);
  let i=list.indexOf(document.activeElement);
  for(const b of [12,13,14,15]){
    if(p.buttons[b]?.pressed&&!padPrev[b]&&list.length){i=(i+((b===12||b===14)?-1:1)+list.length)%list.length;list[i].focus()}
  }
  if(p.buttons[0]?.pressed&&!padPrev[0])document.activeElement?.click();
  padPrev=p.buttons.map(b=>b.pressed);
}
async function loop(){
  if(stopped)return;
  try{
    menuPad();
    if(fireHeld&&view==="game"&&!modal.open&&emitterKinds.has(heldKind())&&performance.now()-lastFire>=300){
      lastFire=performance.now();useSlot(activeSlot);
    }
    const aim=pointer&&view==="game"?game?.aimAt(...pointer):null;
    const events=data?.room?.events||[];
    const d=await post("/api/tick",{token,move:movement(),aim,actions:pending,room_id:data?.room?.id,event_id:events.at(-1)?.id||0});
    apply(d);
  }catch(e){$("#connection").textContent="Verbindung unterbrochen"}
  setTimeout(loop,80);
}
async function init(){
  try{
    await cosmeticsReady;
    await loadItemCatalog();
    art=await (await fetch("/operator.svg")).text();
    if(!token)token=localStorage.getItem("vector-account")||"";
    const r=await post("/api/join",{token,name:"Runner-"+Math.floor(1000+Math.random()*9000)});
    token=r.token;sessionStorage.setItem("vector-token",token);
    apply(await post("/api/tick",{token,move:[0,0],actions:[]}));
    loop();
    if(!localStorage.getItem("vector-account")&&!sessionStorage.getItem("vector-auth-seen")){
      sessionStorage.setItem("vector-auth-seen","1");authDialog();
    }
  }catch(e){$("#main").innerHTML='<div class="detail">Verbindung fehlgeschlagen. Bitte Seite neu laden.</div>';toast(e.message)}
}
init();


