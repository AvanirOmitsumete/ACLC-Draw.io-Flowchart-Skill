// Usage: node check.cjs <projectRoot> <htmlDir> <configJsonFile> <pageIndex...>
const path = require('path');
function loadPlaywright(root){
  const dirs=[root].concat((process.env.FC_PW_DIRS||'').split(path.delimiter).filter(Boolean).map(d=>path.resolve(root,d)), [path.resolve(__dirname,'..')]);
  for (const d of dirs) for (const n of ['playwright-core','playwright']) {
    try { return require(require.resolve(n,{paths:[d]})); } catch(e) {}
  }
  console.error('Playwright not found. One-time fix: run  npm install playwright-core  inside the skill folder ('+path.resolve(__dirname,'..')+').'); process.exit(2);
}
const ROOT=process.argv[2];
const CFG=JSON.parse(require('fs').readFileSync(process.argv[4],'utf8'));
const { chromium } = loadPlaywright(ROOT);
(async()=>{
  const S=process.argv[3]; const which=process.argv.slice(5).map(Number);
  const b=await chromium.launch(require('./browser.cjs').launchOptions());
  for(const n of which){
    const pg=await b.newPage({viewport:{width:1600,height:1000}});
    const f=`${S}/p${String(n).padStart(2,'0')}.html`;
    await pg.goto('file:///'+f.replace(/\\/g,'/'));
    await pg.waitForSelector('#g svg',{timeout:60000});
    await pg.waitForTimeout(1200);
    const r=await pg.evaluate((CFG)=>{
      const LP=CFG.loopbackIdPattern?new RegExp(CFG.loopbackIdPattern):null; const isLP=id=>LP?LP.test(id):false;
      const LG=(CFG.legendIdPrefixes||[]); const isLG=id=>LG.some(p=>id.indexOf(p)===0);
      const cfg=JSON.parse(document.querySelector('#g').getAttribute('data-mxgraph')||'null');
      const host=document.createElement('div');host.style.cssText='position:absolute;left:0;top:0;width:3000px;height:3000px;visibility:hidden';document.body.appendChild(host);
      const g=new Graph(host);const doc=mxUtils.parseXml(cfg?cfg.xml:'');
      const mg=doc.documentElement.getElementsByTagName('mxGraphModel')[0];
      new mxCodec(mg.ownerDocument).decode(mg,g.getModel()); g.view.validate(); const m=g.model;
      const cells=Object.values(m.cells); const out=[];
      const edges=[],verts=[];
      for(const c of cells){const s=g.view.getState(c); if(!s)continue; if(m.isEdge(c))edges.push([c,s]); else if(m.isVertex(c))verts.push([c,s]);}
      const segs=[]; for(const [c,s] of edges){const p=s.absolutePoints||[]; for(let i=0;i<p.length-1;i++) segs.push([c.id,p[i].x,p[i].y,p[i+1].x,p[i+1].y]);}
      function segHit(sg,x0,y0,x1,y1){ // segment vs rect (shrunk)
        let [id,ax,ay,bx,by]=sg; for(let i=0;i<=60;i++){const x=ax+(bx-ax)*i/60,y=ay+(by-ay)*i/60; if(x>x0&&x<x1&&y>y0&&y<y1)return true} return false;}
      const pid=(mg.parentNode&&mg.parentNode.getAttribute&&mg.parentNode.getAttribute('id'))||'';
      for(const [c,s] of edges){ if(!c.value)continue; const bb=s.text&&s.text.boundingBox; if(!bb)continue;
        const x0=bb.x+2,y0=bb.y+2,x1=bb.x+bb.width-2,y1=bb.y+bb.height-2;
        let hit=null; for(const sg of segs){ if(segHit(sg,x0,y0,x1,y1)){hit=sg;break;} }
        if(hit){ const own=segs.filter(q=>q[0]===c.id); let best=null,bd=1e9; const cx=(x0+x1)/2,cy=(y0+y1)/2;
          for(const q of own){const d=Math.abs((q[1]+q[3])/2-cx)+Math.abs((q[2]+q[4])/2-cy); if(d<bd){bd=d;best=q}}
          const vert=best&&Math.abs(best[1]-best[3])<1;
          out.push('LBL|'+pid+'|'+c.id+'|'+(hit[0]===c.id?'own':'other:'+hit[0])+'|'+(vert?'v':'h')+'|'+Math.round(x1-x0)+'|'+Math.round(y1-y0)); }
        for(const [v,vs] of verts){ const a=vs; if(!(x1<a.x||x0>a.x+a.width||y1<a.y||y0>a.y+a.height)) {out.push('SHP|'+pid+'|'+c.id+'|'+v.id);break;} }
      }
      for(const sg of segs){ const e=m.getCell(sg[0]); const sid=e.source&&e.source.id,tid=e.target&&e.target.id;
        for(const [v,vs] of verts){ if(v.id===sid||v.id===tid)continue; if(/ellipse|text/.test(v.style||'')&&0)continue;
          if(segHit(sg,vs.x+3,vs.y+3,vs.x+vs.width-3,vs.y+vs.height-3)){out.push('EDGE|'+pid+'|'+sg[0]+'|through '+v.id);break;} } }

      // extra audits
      for(const sg of segs){ if(Math.abs(sg[1]-sg[3])>1.5&&Math.abs(sg[2]-sg[4])>1.5) out.push('DIAG|'+pid+'|'+sg[0]); }
      for(let i=0;i<verts.length;i++)for(let j=i+1;j<verts.length;j++){const a=verts[i][1],b=verts[j][1]; const ia=verts[i][0],ib=verts[j][0];
        if(ia.parent!==ib.parent)continue; const ov=Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x), oh=Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y);
        if(ov>4&&oh>4) out.push('OVERLAP|'+pid+'|'+ia.id+'|'+ib.id+'|'+Math.round(ov)+'x'+Math.round(oh)); }
      const pairs={}; for(const [c] of edges){ if(c.source&&c.target){const k=c.source.id+'>'+c.target.id; pairs[k]=(pairs[k]||0)+1; if(pairs[c.target.id+'>'+c.source.id] && !/cylinder/.test((c.source.style||'')+(c.target.style||''))) out.push('BIDIR|'+pid+'|'+k+' (has reverse)');}}
      for(const k in pairs) if(pairs[k]>1) out.push('DUP|'+pid+'|'+k);
      for(const [c] of edges){ if((!c.source||!c.target) && !isLP(c.id)) out.push('DANGLING|'+pid+'|'+c.id); }
      for(const [v,vs] of verts){ if(v.style&&/rhombus/.test(v.style)){ const o=edges.filter(([c])=>c.source===v); const lab=o.map(([c])=>(c.value||'').replace(/<[^>]*>/g,'')); if(isLG(v.id)) continue; if(CFG.decisionsNeedYesNo===false) continue; if(o.length!==2) out.push('EXITS|'+pid+'|'+v.id+'|'+o.length+' exits (a decision needs exactly 2: Yes and No)');
        else { const L2=lab.map(l=>{const w=l.trim().toLowerCase().match(/^(yes|no)\b/);return w?w[1]:'?'}).sort().join('/'); if(L2!=='no/yes') out.push('NOLABEL|'+pid+'|'+v.id+'|'+lab.join('/')+' (one exit must start with Yes, the other with No)'); } } }

      for(const [c,s] of edges){const p=s.absolutePoints||[]; if(p.length<4)continue; for(let i=1;i<p.length-2;i++){const L=Math.hypot(p[i+1].x-p[i].x,p[i+1].y-p[i].y); const a=p[i],b=p[i+1],pre=p[i-1],nx=p[i+2]; const turn=(Math.abs(pre.x-a.x)<0.6)!==(Math.abs(a.x-b.x)<0.6); if(L>0.5&&L<26&&turn) out.push('JOG|'+pid+'|'+c.id+'|'+Math.round(L)+'|'+(c.source?c.source.id:'')+'>'+(c.target?c.target.id:'')+'|'+p[0].x.toFixed(1)+','+p[0].y.toFixed(1)+'|'+p[p.length-1].x.toFixed(1)+','+p[p.length-1].y.toFixed(1)+'|'+p.length);}}

      const lb=edges.filter(([c,s])=>c.value&&s.text&&s.text.boundingBox).map(([c,s])=>[c,s.text.boundingBox]);
      for(let i=0;i<lb.length;i++)for(let j=i+1;j<lb.length;j++){const a=lb[i][1],b=lb[j][1]; const ov=Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x); if(ov<=0)continue;
        const vgap=Math.max(b.y-(a.y+a.height), a.y-(b.y+b.height)); if(vgap<16){ const up=a.y<b.y?lb[i]:lb[j], lo=a.y<b.y?lb[j]:lb[i]; const lowSrc=[lo[0].source,lo[0].target].filter(v=>v&&!/cylinder/.test(v.style||''))[0]; out.push('CROWD|'+pid+'|'+up[0].id+'|'+lo[0].id+'|'+Math.round(16-vgap)+'|'+(lowSrc?lowSrc.id:'')); } }
      for(const [v,vs] of verts){ const tb=vs.text&&vs.text.boundingBox; if(!tb)continue; const isCyl=/cylinder/.test(v.style||''); const lim=vs.height-(isCyl?18:0);
        if(tb.height>lim+3 || tb.width>vs.width+12) out.push('FIT|'+pid+'|'+v.id+'|text '+Math.round(tb.width)+'x'+Math.round(tb.height)+' in '+Math.round(vs.width)+'x'+Math.round(vs.height)); }
      for(const [c,s] of edges){ if(!c.source||!c.target)continue; const p=s.absolutePoints||[]; if(isLP(c.id))continue; let bends=0; for(let i=1;i<p.length-1;i++){const h1=Math.abs(p[i].y-p[i-1].y)<0.6,h2=Math.abs(p[i+1].y-p[i].y)<0.6,v1=Math.abs(p[i].x-p[i-1].x)<0.6,v2=Math.abs(p[i+1].x-p[i].x)<0.6; if((h1&&v2&&!v1)||(v1&&h2&&!h1)) bends++;} if(bends>=2) out.push('MANYBEND|'+pid+'|'+c.id+'|'+bends+'|'+c.source.id+'>'+c.target.id);}
      for(const [c,s] of edges){const p=s.absolutePoints||[]; if(p.length<2)continue; const n=p.length; const L=Math.hypot(p[n-1].x-p[n-2].x,p[n-1].y-p[n-2].y); const F=Math.hypot(p[1].x-p[0].x,p[1].y-p[0].y); const tot=p.slice(1).reduce((a,q,k)=>a+Math.hypot(q.x-p[k].x,q.y-p[k].y),0);
        if(L<CFG.minLastSegment && !isLP(c.id)) out.push('SHORT|'+pid+'|'+c.id+'|last '+Math.round(L)+'|'+(c.source?c.source.id:'')+'>'+(c.target?c.target.id:'-')+'|'+(c.value?'lab':''));
        else if(n>2 && F<CFG.minFirstSegment) out.push('SHORT|'+pid+'|'+c.id+'|first '+Math.round(F)+'|'+(c.source?c.source.id:'')+'>'+(c.target?c.target.id:'-')); }
      for(let i=0;i<verts.length;i++)for(let j=i+1;j<verts.length;j++){const a=verts[i][1],b=verts[j][1],ia=verts[i][0],ib=verts[j][0]; if(ia.parent!==ib.parent)continue; if(!ia.style||!ib.style)continue; if(isLG(ia.id)||isLG(ib.id))continue;
        const ox=Math.min(a.x+a.width,b.x+b.width)-Math.max(a.x,b.x), oy=Math.min(a.y+a.height,b.y+b.height)-Math.max(a.y,b.y);
        const gy=-oy, gx=-ox; if(ox>8 && gy>=-1 && gy<CFG.minShapeGap) out.push('GAP|'+pid+'|'+ia.id+'|'+ib.id+'|v '+Math.round(gy)); else if(oy>8 && gx>=-1 && gx<CFG.minShapeGap) out.push('GAP|'+pid+'|'+ia.id+'|'+ib.id+'|h '+Math.round(gx)); }
      // collinear overlap of different edges, not sharing a target/source
      const R=(c,sg)=>sg;
      for(let i=0;i<segs.length;i++)for(let j=i+1;j<segs.length;j++){const a=segs[i],b=segs[j]; if(a[0]===b[0])continue; const ea=m.getCell(a[0]),eb=m.getCell(b[0]);
        if(isLP(a[0])||isLP(b[0]))continue; if((ea.target&&eb.target&&ea.target===eb.target)||(ea.source&&eb.source&&ea.source===eb.source))continue;
        const av=Math.abs(a[1]-a[3])<1,bv=Math.abs(b[1]-b[3])<1,ah=Math.abs(a[2]-a[4])<1,bh=Math.abs(b[2]-b[4])<1;
        if(av&&bv&&Math.abs(a[1]-b[1])<3){const o=Math.min(Math.max(a[2],a[4]),Math.max(b[2],b[4]))-Math.max(Math.min(a[2],a[4]),Math.min(b[2],b[4])); if(o>6) out.push('EOVER|'+pid+'|'+a[0]+'|'+b[0]+'|v '+Math.round(o));}
        if(ah&&bh&&Math.abs(a[2]-b[2])<3){const o=Math.min(Math.max(a[1],a[3]),Math.max(b[1],b[3]))-Math.max(Math.min(a[1],a[3]),Math.min(b[1],b[3])); if(o>6) out.push('EOVER|'+pid+'|'+a[0]+'|'+b[0]+'|h '+Math.round(o));} }
      // edge running along a shape border without being its own
      for(const sg of segs){const e=m.getCell(sg[0]); if(isLP(sg[0]))continue; for(const [v,vs] of verts){ if(e.source&&e.source.id===v.id||e.target&&e.target.id===v.id)continue; if(/text/.test(v.style||'')&&!/shape/.test(v.style||''))continue;
        const near=(p,q)=>Math.abs(p-q)<5; const x0=vs.x,x1=vs.x+vs.width,y0=vs.y,y1=vs.y+vs.height;
        if(Math.abs(sg[1]-sg[3])<1&&(near(sg[1],x0)||near(sg[1],x1))){const o=Math.min(Math.max(sg[2],sg[4]),y1)-Math.max(Math.min(sg[2],sg[4]),y0); if(o>10)out.push('GRAZE|'+pid+'|'+sg[0]+'|'+v.id);}
        if(Math.abs(sg[2]-sg[4])<1&&(near(sg[2],y0)||near(sg[2],y1))){const o=Math.min(Math.max(sg[1],sg[3]),x1)-Math.max(Math.min(sg[1],sg[3]),x0); if(o>10)out.push('GRAZE|'+pid+'|'+sg[0]+'|'+v.id);} } }
      // shapes out of text-box, empty shapes
      for(const [v,vs] of verts){ if(!v.value&&!/ellipse|swimlane/.test(v.style||'')&&vs.width>30) { if(!isLG(v.id)) out.push('EMPTY|'+pid+'|'+v.id); } }
      return [...new Set(out)];
    }, CFG);
    console.log('PAGE',n, r.length? '\n  '+r.join('\n  '):'ok');
    await pg.close();
  }
  await b.close();
})();
