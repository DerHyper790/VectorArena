/* Shared flat cosmetic artwork for the locker and the game. */
const skinImages = {};
const cosmeticImages = {};
const cosmeticsReady = fetch("/cosmetics.json").then(r=>r.json()).then(items=>{
  for(const item of items){
    cosmeticImages[item.id]=item.image;
    if(item.slot==="Operator"){
      const img=new Image(); img.src="/assets/"+encodeURIComponent(item.image); skinImages[item.id]=img;
    }
  }
}).catch(()=>{});
function mountPreview(host, color, kind="Operator", id="default"){
  const stage=document.createElement("div"); stage.className="flat-preview";
  const img=document.createElement("img");
  img.alt="2D-Vorschau"; img.draggable=false;
  img.src="/assets/"+encodeURIComponent(cosmeticImages[id]||("skin_default.svg"));
  stage.style.setProperty("--preview-color",color);stage.append(img);host.replaceChildren(stage);
  let angle=-18,down=false,last=0;
  img.style.transform="rotate("+angle+"deg)";
  stage.onpointerdown=e=>{down=true;last=e.clientX;stage.setPointerCapture(e.pointerId)};
  stage.onpointermove=e=>{if(down){angle+=(e.clientX-last)*.7;last=e.clientX;img.style.transform="rotate("+angle+"deg)"}};
  stage.onpointerup=stage.onpointercancel=()=>{down=false};
}
