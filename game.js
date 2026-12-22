/* Top-down world renderer with smooth camera and a live minimap. */
const lootColors={Common:"#a6aeb9",Uncommon:"#4ade80",Rare:"#3b82f6",Epic:"#a855f7",Legendary:"#fbbf24",Mythic:"#fb7185"};
const lootGlyph={med:"+",cell:"ϟ",armor:"◇",focus:"✦",wood:"▥",crate:"▣",pulse:"◈",prism:"◉",wave:"≋",small:"♢",bigshield:"⬡",dash:"»",guard:"◇"};
let weaponDefs={},ammoDefs={},weaponImages={};
async function loadItemCatalog(){
  const [w,a]=await Promise.all([fetch("/weapons.json").then(r=>r.json()),fetch("/ammo.json").then(r=>r.json())]);
  weaponDefs=w;ammoDefs=a;
  for(const [id,def] of Object.entries(w)){
    const img=new Image();img.src="/assets/"+encodeURIComponent(def.image);weaponImages[id]=img;
  }
}
class ArenaView {
  constructor(canvas,me){
    this.canvas=canvas;this.c=canvas.getContext("2d");this.me=me;this.room=null;this.alive=true;
    this.pos=new Map();this.fx=[];this.seen=0;this.cam=[0,0];canvas.width=1500;canvas.height=930;
    this.map=document.createElement("canvas");this.map.className="minimap";this.map.width=320;this.map.height=200;
    canvas.parentElement.append(this.map);
    this.frame=this.frame.bind(this);requestAnimationFrame(this.frame);
  }
  stop(){this.alive=false;this.map.remove()}
  worldAt(clientX,clientY){
    if(this.stageView){
      const b=this.canvas.getBoundingClientRect(),v=this.stageView;
      return [(clientX-b.left-v.ox)/v.scale,(clientY-b.top-v.oy)/v.scale];
    }
    if(!this.view)return null;
    const b=this.canvas.getBoundingClientRect();
    return [this.cam[0]+(clientX-b.left)/this.view,this.cam[1]+(clientY-b.top)/this.view];
  }
  aimAt(clientX,clientY){
    const p=this.worldAt(clientX,clientY),me=this.room?.actors.find(a=>a.id===this.me);
    if(!p||!me)return null;
    const x=p[0]-me.x,y=p[1]-me.y,n=Math.hypot(x,y);
    return n>1?[x/n,y/n]:null;
  }
  update(r){
    if(this.room&&this.room.phase!==r.phase){this.pos.clear();this.cam=[0,0]}
    this.room=r;
    if(!this.terrainCache&&!this.terrainPending){
      this.terrainPending=true;
      const prepare=()=>{this.terrainPending=false;if(this.alive&&this.room?.id===r.id)this.terrain(r)};
      if(window.requestIdleCallback)requestIdleCallback(prepare,{timeout:1000});else setTimeout(prepare,0);
    }
    for(const a of r.actors)if(!this.pos.has(a.id))this.pos.set(a.id,{x:a.x,y:a.y,angle:a.angle});
    for(const e of r.events)if(e.id>this.seen){this.fx.push({...e,born:performance.now()});this.seen=e.id}
  }
  circle(x,y,rad,fill,stroke){
    const c=this.c;c.beginPath();c.arc(x,y,rad,0,Math.PI*2);
    if(fill){c.fillStyle=fill;c.fill()}if(stroke){c.strokeStyle=stroke;c.stroke()}
  }
  poly(p,fill,stroke){
    const c=this.c;c.beginPath();p.forEach(([x,y],i)=>i?c.lineTo(x,y):c.moveTo(x,y));c.closePath();
    if(fill){c.fillStyle=fill;c.fill()}if(stroke){c.strokeStyle=stroke;c.stroke()}
  }
  grass(w,h){
    const key=w+"x"+h;
    this.grassCache??=new Map();
    let img=this.grassCache.get(key);
    if(!img){
      img=document.createElement("canvas");img.width=Math.round(w);img.height=Math.round(h);
      this.paintGrass(img.getContext("2d"),w,h);
      if(this.grassCache.size>3)this.grassCache.clear();
      this.grassCache.set(key,img);
    }
    this.c.drawImage(img,0,0,w,h);
  }
  paintGrass(c,w,h){
    c.fillStyle="#659747";c.fillRect(0,0,w,h);
    c.strokeStyle="#527e3b";c.lineWidth=1.5;c.globalAlpha=.48;
    c.beginPath();
    for(let x=0;x<w;x+=32){c.moveTo(x,0);c.lineTo(x,h)}
    for(let y=0;y<h;y+=32){c.moveTo(0,y);c.lineTo(w,y)}
    c.stroke();c.globalAlpha=1;
    for(let i=0;i<Math.floor(w*h/1800);i++){
      const x=(i*137+17)%w,y=(i*83+23)%h;
      c.strokeStyle=i%2?"#78a653":"#58883c";c.lineWidth=1.5;
      c.beginPath();c.moveTo(x-3,y);c.lineTo(x-5,y-4);c.moveTo(x,y);c.lineTo(x+2,y-5);c.stroke();
    }
  }
  terrain(r){
    const key=r.id+":"+JSON.stringify(r.builds);
    if(this.terrainCache?.key===key)return this.terrainCache.img;
    const img=document.createElement("canvas");img.width=1600;img.height=1000;
    const prev=this.c;this.c=img.getContext("2d");
    try{
      const c=this.c;this.grass(1600,1000);
      for(let i=0;i<95;i++){
        const x=22+(i*173)%1550,y=22+(i*257)%950,z=12+i%10;
        if(r.walls.some(([wx,wy,ww,wh])=>x+z>wx&&x-z<wx+ww&&y+z>wy&&y-z<wy+wh))continue;
        if(i%4===0)this.rock(x,y,z*.72);else this.shrub(x,y,z,i%3);
      }
      for(const [x,y,w,h] of [...r.walls,...r.builds]){
        c.fillStyle="#34472f66";c.fillRect(x+4,y+5,w,h);
        c.fillStyle="#a66c3a";c.fillRect(x,y,w,h);
        c.strokeStyle="#493e2b";c.lineWidth=3;c.strokeRect(x,y,w,h);
        c.fillStyle="#ca9658";c.fillRect(x+2,y+2,Math.max(1,w-4),Math.min(4,h-3));
        c.strokeStyle="#75502e";c.lineWidth=1.5;
        if(w>h){
          for(let u=13;u<w-3;u+=15){c.beginPath();c.moveTo(x+u,y+5);c.lineTo(x+u,y+h-2);c.stroke()}
        }else{
          for(let u=13;u<h-3;u+=15){c.beginPath();c.moveTo(x+3,y+u);c.lineTo(x+w-2,y+u);c.stroke()}
        }
      }
    }finally{this.c=prev}
    this.terrainCache={key,img};return img;
  }
  shrub(x,y,size=23,variant=0){
    const c=this.c,edge="#304832",colors=[["#418448","#6baa53"],["#a18b3b","#c2aa4b"],["#397b50","#58a05d"]][variant%3];
    this.circle(x+4,y+6,size+2,"#304b354f");
    c.lineWidth=3.5;c.lineJoin="round";
    c.beginPath();
    for(let i=0;i<=48;i++){
      const a=i/48*Math.PI*2,r=size*(1+.085*Math.cos(a*8));
      const xx=x+Math.cos(a)*r,yy=y+Math.sin(a)*r;
      if(i)c.lineTo(xx,yy);else c.moveTo(xx,yy);
    }
    c.closePath();c.fillStyle=colors[0];c.fill();c.strokeStyle=edge;c.stroke();
    this.circle(x-size*.17,y-size*.22,size*.64,colors[1]);
    this.circle(x-size*.42,y-size*.43,size*.15,"#ffffff26");
  }
  rock(x,y,size=15){
    const c=this.c;c.lineWidth=3;
    this.circle(x+3,y+4,size+2,"#344b354d");
    this.poly([[x-size,y-3],[x-size*.55,y-size*.82],[x+size*.4,y-size],
      [x+size,y-size*.25],[x+size*.85,y+size*.7],[x-size*.4,y+size*.9]],"#748481","#394d48");
    this.poly([[x-size*.7,y-3],[x-size*.4,y-size*.65],[x+size*.3,y-size*.8],[x+size*.55,y-2]],"#98a6a0");
  }
  avatar(a,p,own=false){
    const c=this.c;c.save();c.translate(p.x,p.y);c.lineWidth=2.8;c.lineJoin="round";
    this.circle(3,5,14,"#283e3266");
    if(own)this.circle(0,0,20,null,"#f8e98f");
    c.rotate(p.angle||0);
    const skin=typeof skinImages!=="undefined"&&skinImages[a.skin||"default"];
    if(skin?.complete&&skin.naturalWidth){
      c.drawImage(skin,-23,-23,46,46);
      const held=a.inv?(a.inv[(typeof activeSlot==="number"?activeSlot:1)-1]||"").split("@")[0]:a.held;
      if(weaponDefs[held]){c.translate(16,0);c.scale(.65,.65);if(a.weapon_skin==="carbon")c.filter="grayscale(1) brightness(.65)";this.itemArt(held,0,0,"#5cc8d8")}
      c.restore();return;
    }
    this.circle(0,0,13,a.npc?"#80ad56":"#e6ae62","#374336");
    this.circle(-4,-5,7,"#ffcf88");
    c.fillStyle=a.color||"#fbbf24";c.strokeStyle="#374336";c.lineWidth=2;
    c.beginPath();c.ellipse(-5,0,5,12,0,0,Math.PI*2);c.fill();c.stroke();
    this.circle(5,-11,4,"#eeb975","#374336");this.circle(5,11,4,"#eeb975","#374336");
    const held=a.inv?(a.inv[(typeof activeSlot==="number"?activeSlot:1)-1]||"").split("@")[0]:a.held;
    if(weaponDefs[held]){
      c.save();c.translate(16,0);c.scale(.65,.65);
      if(a.weapon_skin==="carbon")c.filter="grayscale(1) brightness(.65)";
      this.itemArt(held,0,0,"#5cc8d8");c.restore();
    }
    c.restore();
  }
  woodCrate(x,y,s=16){
    const c=this.c;c.save();c.translate(x,y);c.lineWidth=2.5;
    c.fillStyle="#35452c55";c.fillRect(-s+3,-s+5,s*2,s*2);
    c.fillStyle="#a56836";c.fillRect(-s,-s,s*2,s*2);
    c.strokeStyle="#493b2c";c.strokeRect(-s,-s,s*2,s*2);
    c.strokeStyle="#69452d";c.lineWidth=2;
    for(let i=1;i<4;i++){const u=-s+i*s/2;c.beginPath();c.moveTo(u,-s+2);c.lineTo(u,s-2);c.stroke()}
    c.strokeStyle="#d29852";c.lineWidth=4;c.beginPath();c.moveTo(-s+3,s-3);c.lineTo(s-3,-s+3);c.stroke();
    c.restore();
  }
  portal(x,y,s,t){
    const c=this.c;c.save();c.translate(x,y);c.lineWidth=3;
    this.circle(3,5,s+4,"#32463c66");
    this.circle(0,0,s+2,"#274f62","#293d42");
    this.circle(0,0,s-4,"#397b99","#72b9ce");
    c.rotate(t*.00035);
    for(let i=0;i<12;i++){
      const a=i*Math.PI/6;
      this.circle(Math.cos(a)*(s-8),Math.sin(a)*(s-8),3,i%3?"#69c4d2":"#ef7592");
    }
    this.circle(0,0,s*.49,"#a9eff0","#356f90");
    this.circle(-s*.16,-s*.18,s*.13,"#e3ffff");c.restore();
  }
  itemArt(kind,x,y,col){
    const c=this.c;c.save();c.translate(x,y);c.lineWidth=2;c.lineJoin="round";
    const edge="#364139";
    const img=weaponImages[kind];
    if(img?.complete&&img.naturalWidth){
      c.drawImage(img,-17,-14,34,28);
    }else if(ammoDefs[kind]){
      c.fillStyle=ammoDefs[kind].color;c.strokeStyle=edge;
      for(let i=0;i<3;i++){c.fillRect(-8+i*6,-7,4,14);c.strokeRect(-8+i*6,-7,4,14)}
    }else if(["small","bigshield","med","cell","armor"].includes(kind)){
      const s=kind==="bigshield"?1.2:.9;c.scale(s,s);
      this.circle(0,3,8,col,edge);
      c.fillStyle="#e9dbad";c.fillRect(-4,-7,8,4);
      c.strokeStyle=edge;c.strokeRect(-4,-9,8,4);
      this.circle(-3,0,2,"#ffffff9c");
      if(kind==="med"){c.fillStyle="#fff";c.fillRect(-1,0,2,6);c.fillRect(-3,2,6,2)}
    }else if(kind==="scar"||kind==="pump"||kind==="burst"){
      this.poly([[-12,-5],[-5,-8],[9,-7],[13,-2],[11,4],[4,7],[-10,6]],kind==="scar"?"#fbbf24":col,edge);
      this.circle(6,0,4,"#76d7e2",edge);
      if(kind==="pump")this.circle(-5,0,3,"#b8e4ed",edge);
    }else if(kind==="prism"){
      this.poly([[-10,1],[-3,-8],[6,-7],[11,0],[4,8],[-5,7]],col,edge);
      this.poly([[-3,-8],[2,0],[4,8],[-5,7]],"#ffffff55");
    }else if(kind==="wave"){
      this.circle(0,0,9,col,edge);
      this.circle(0,0,5,"#385e60",edge);
      this.circle(0,0,2,"#cbffff");
    }else{
      c.rotate(-.35);
      this.poly([[-11,-5],[-5,-8],[5,-7],[10,-3],[10,4],[4,7],[-8,6],[-11,3]],col,edge);
      this.circle(4,0,5,"#70d5de",edge);
      this.circle(3,-2,2,"#dbffff");
    }
    c.restore();
  }
  resize(){
    const w=this.canvas.clientWidth||800,h=this.canvas.clientHeight||500,d=Math.min(2,window.devicePixelRatio||1);
    if(this.canvas.width!==Math.round(w*d)||this.canvas.height!==Math.round(h*d)){
      this.canvas.width=Math.round(w*d);this.canvas.height=Math.round(h*d);
    }
    return [w,h,d];
  }
  deploymentScene(t,w,h,d){
    const c=this.c,r=this.room,stage=r.phase==="staging",sw=stage?800:1600,sh=stage?500:1000;
    c.setTransform(d,0,0,d,0,0);
    if(stage){
      this.grass(w,h);
      const scale=Math.min(w/800,h/500);
      this.stageView={scale,ox:(w-800*scale)/2,oy:(h-500*scale)/2};
      c.setTransform(d*scale,0,0,d*scale,d*(w-800*scale)/2,d*(h-500*scale)/2);
      for(const [x,y,z,v] of [[85,90,25,0],[205,150,28,2],[650,90,29,1],[690,365,31,1],[150,390,29,1],[310,420,21,0],[570,410,27,2]]){
        this.shrub(x,y,z,v);
      }
      this.rock(275,230,17);this.rock(475,355,12);
      for(const [x,y] of [[120,250],[235,70],[250,60],[267,74]])this.woodCrate(x,y,15);
      this.portal(400,250,42,t);
      const me=r.actors.find(a=>a.id===this.me);
      for(const a of r.actors){
        if(!a.alive)continue;
        const p=this.pos.get(a.id)||a;
        p.x+=(a.x-p.x)*.3;p.y+=(a.y-p.y)*.3;
        if(a.id===this.me)this.aimLocally(p);
        this.avatar(a,p,a.id===this.me);
        if(a.id===this.me||(me&&Math.hypot(me.x-a.x,me.y-a.y)<55)){
          c.font="bold 10px system-ui";c.textAlign="center";c.lineWidth=3;c.strokeStyle="#334531";
          c.strokeText(a.name,p.x,p.y-19);c.fillStyle="#fff";c.fillText(a.name,p.x,p.y-19);c.textAlign="left";
        }
      }
    }else{
      const sea=c.createLinearGradient(0,0,w,h);sea.addColorStop(0,"#123650");sea.addColorStop(1,"#21828c");
      c.fillStyle=sea;c.fillRect(0,0,w,h);
      const scale=Math.min(w/1600,h/1000)*.96;
      c.setTransform(d*scale,0,0,d*scale,d*(w-1600*scale)/2,d*(h-1000*scale)/2);
      this.grass(1600,1000);
      if(r.deployment.route){
        const [x,y,x2,y2]=r.deployment.route;c.strokeStyle="#f5e8a9";c.lineWidth=5;c.setLineDash([18,16]);
        c.beginPath();c.moveTo(x,y);c.lineTo(x2,y2);c.stroke();c.setLineDash([]);
        const [px,py]=r.deployment.plane;c.save();c.translate(px,py);c.rotate(Math.atan2(y2-y,x2-x));
        this.poly([[38,0],[12,-8],[-1,-10],[-18,-38],[-27,-38],[-14,-8],[-32,-5],[-40,-15],[-47,-15],[-39,0],[-47,15],[-40,15],[-32,5],[-14,8],[-27,38],[-18,38],[-1,10],[12,8]],"#f4dfaa","#3a4536");
        this.poly([[25,0],[9,-4],[9,4]],"#48c8e2");c.restore();
      }
    }
    this.map.style.display="none";
  }
  frame(t){
    if(!this.alive)return;
    const c=this.c,r=this.room,[w,h,d]=this.resize();
    const me=r?.actors.find(a=>a.id===this.me);
    if(r&&(r.phase==="staging"||(r.phase==="flight"&&me?.drop==="aboard"))){
      this.stageView=null;
      this.deploymentScene(t,w,h,d);requestAnimationFrame(this.frame);return;
    }
    this.stageView=null;
    const scale=Math.min(w/900,h/580)*1.35,vw=w/scale,vh=h/scale;
    c.setTransform(d*scale,0,0,d*scale,0,0);
    c.fillStyle="#273e44";c.fillRect(0,0,vw,vh);
    this.map.style.display="block";
    if(r){
      for(const a of r.actors){
        const p=this.pos.get(a.id);if(!p)continue;
        p.x+=(a.x-p.x)*.25;p.y+=(a.y-p.y)*.25;
        p.angle+=Math.atan2(Math.sin(a.angle-p.angle),Math.cos(a.angle-p.angle))*.25;
      }
      const target=this.pos.get(r.camera)||{x:800,y:500};
      const tx=target.x-vw/2,ty=target.y-vh/2;
      this.cam[0]+=(tx-this.cam[0])*.18;this.cam[1]+=(ty-this.cam[1])*.18;
      const [cx,cy]=this.cam;c.save();c.translate(-cx,-cy);
      this.view=scale;
      const own=this.pos.get(this.me);if(own)this.aimLocally(own);
      c.drawImage(this.terrain(r),0,0);
      for(const s of r.structures||[]){
        if(s.kind==="wall")continue;
        const [x,y,w,h]=s.rect;
        c.fillStyle=s.kind==="collector"?"#d2a84e":"#4cb9c9";c.fillRect(x+5,y+5,w-10,h-10);
        c.fillStyle="#1d3443";c.font="bold 17px system-ui";c.textAlign="center";
        c.fillText(s.kind==="collector"?"◆":"+",
          x+w/2,y+h/2+6);c.textAlign="left";
      }
      for(const d of r.doors){
        c.fillStyle=d.open?"#90bc9b66":"#b58d57";c.fillRect(d.x,d.y,d.open?5:d.w,d.h);
      }
      if(r.mode==="Horde"){
        const b=r.base;this.circle(b.x,b.y,42,"#38bdf844","#67e8f9");
        this.poly([[b.x,b.y-28],[b.x+26,b.y-12],[b.x+20,b.y+24],[b.x-20,b.y+24],[b.x-26,b.y-12]],"#355b74","#96e9f4");
        c.fillStyle="#fff";c.font="bold 13px system-ui";c.textAlign="center";c.fillText("KERN "+Math.max(0,b.hp),b.x,b.y-38);c.textAlign="left";
      }
      for(const l of r.loot){
        if(l.x<cx-25||l.y<cy-25||l.x>cx+vw+25||l.y>cy+vh+25)continue;
        const col=lootColors[l.rarity]||"#fff";
        const shimmer=.5+.5*Math.sin(t*.003+l.x);
        c.save();c.globalAlpha=.10+.16*shimmer;
        this.circle(l.x,l.y,17+shimmer*3,col);c.restore();
        c.lineWidth=2;this.circle(l.x,l.y,14,col+"32",col);
        if(l.kind==="crate"){
          this.woodCrate(l.x,l.y,10);
        }else this.itemArt(l.kind,l.x,l.y,col);
      }
      for(const a of r.actors){
        if(!a.alive)continue;
        const p=this.pos.get(a.id);if(!p)continue;
        c.save();c.translate(p.x,p.y);c.lineWidth=2;
        if(a.drop==="glide"){
          c.strokeStyle="#e1e9ed";c.beginPath();c.moveTo(-14,-4);c.lineTo(-22,-29);c.moveTo(14,-4);c.lineTo(22,-29);c.stroke();
          c.fillStyle="#ffab3d";c.beginPath();c.arc(0,-29,24,Math.PI,0);c.closePath();c.fill();
          c.strokeStyle="#744b2b";c.stroke();
        }
        if(a.id===this.me)this.circle(0,0,21,null,"#fff");
        if(a.guard)this.circle(0,0,25,"#3b82f633","#60a5fa");
        c.restore();
        this.avatar(a,p,a.id===this.me);
        c.fillStyle="#15252b";c.fillRect(p.x-18,p.y-25,36,4);
        c.fillStyle=a.down?"#fb7185":"#22c55e";c.fillRect(p.x-18,p.y-25,36*Math.max(0,a.hp)/100,4);
        c.font="bold 11px system-ui";c.textAlign="center";c.fillStyle="#f1f5f9";
        c.fillText(a.name+(a.down?" · DOWN":""),p.x,p.y-30);c.textAlign="left";
      }
      if(r.mode!=="Horde"){
        c.fillStyle="#6d54b64b";c.beginPath();c.rect(-2000,-2000,5600,5000);
        c.arc(800,500,r.radius,0,Math.PI*2,true);c.fill("evenodd");
        c.lineWidth=4;c.strokeStyle="#b49cff";c.beginPath();c.arc(800,500,r.radius,0,Math.PI*2);c.stroke();
      }
      this.fx=this.fx.filter(e=>t-e.born<850);
      for(const e of this.fx){
        if(e.x===undefined)continue;
        if(e.kind==="beam"){
          const q=(t-e.born)/230;if(q>=1)continue;
          c.save();c.globalAlpha=1-q;c.lineCap="round";
          c.strokeStyle=e.color;c.lineWidth=7*(1-q)+2;c.beginPath();c.moveTo(e.x,e.y);c.lineTo(e.tx,e.ty);c.stroke();
          c.strokeStyle="#fff";c.lineWidth=2;c.stroke();c.restore();continue;
        }
        const q=Math.max(0,(t-e.born)/850);c.globalAlpha=1-q;c.lineWidth=2;
        this.circle(e.x,e.y,8+q*28,null,e.critical?"#ffd35a":"#65eaff");
        if(e.kind==="tag"){
          c.fillStyle=e.critical?"#ffd35a":"#fff";c.font="900 21px system-ui";c.textAlign="center";
          c.fillText("-"+e.amount,e.x+10,e.y-18-q*35);c.textAlign="left";
        }
        if(e.kind==="emote"||e.kind==="spray"){
          c.fillStyle="#fbd05e";c.font="900 22px system-ui";c.textAlign="center";
          c.fillText(e.kind==="emote"?"✦":"✳",e.x,e.y-25-q*28);c.textAlign="left";
        }
        c.globalAlpha=1;
      }
      c.restore();
      if(!this.lastMap||t-this.lastMap>250){this.drawMap(r);this.lastMap=t}
    }
    requestAnimationFrame(this.frame);
  }
  drawMap(r){
    const c=this.map.getContext("2d");c.setTransform(.2,0,0,.2,0,0);
    c.fillStyle="#263e3a";c.fillRect(0,0,1600,1000);
    c.fillStyle="#71827c";for(const [x,y,w,h] of r.walls)c.fillRect(x,y,w,h);
    if(r.mode!=="Horde"){
      c.strokeStyle="#c3a7ff";c.lineWidth=9;c.beginPath();c.arc(800,500,r.radius,0,Math.PI*2);c.stroke();
    }
    const a=r.actors.find(x=>x.id===r.camera);
    if(a){c.fillStyle="#fff";c.beginPath();c.arc(a.x,a.y,19,0,Math.PI*2);c.fill()}
  }
  aimLocally(p){
    if(typeof pointer==="undefined"||!pointer)return;
    const world=this.worldAt(...pointer);
    if(world&&Math.hypot(world[0]-p.x,world[1]-p.y)>1)
      p.angle=Math.atan2(world[1]-p.y,world[0]-p.x);
  }
}

