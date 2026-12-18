// Usage: node shot.cjs <projectRoot> <htmlDir> <pageIndex...>   -> writes p<NN>.png next to the html
const path = require('path');
function loadPlaywright(root){
  const dirs=[root].concat((process.env.FC_PW_DIRS||'').split(path.delimiter).filter(Boolean).map(d=>path.resolve(root,d)), [path.resolve(__dirname,'..')]);
  for (const d of dirs) for (const n of ['playwright-core','playwright']) {
    try { return require(require.resolve(n,{paths:[d]})); } catch(e) {}
  }
  console.error('Playwright not found. One-time fix: run  npm install playwright-core  inside the skill folder ('+path.resolve(__dirname,'..')+').'); process.exit(2);
}
const { chromium } = loadPlaywright(process.argv[2]);
(async()=>{
  const S=process.argv[3]; const which=process.argv.slice(4).map(Number);
  const b=await chromium.launch(require('./browser.cjs').launchOptions());
  for(const n of which){
    const pg=await b.newPage({viewport:{width:1600,height:1000}});
    const f=`${S}/p${String(n).padStart(2,'0')}.html`;
    await pg.goto('file:///'+f.replace(/\\/g,'/'));
    await pg.waitForSelector('#g svg',{timeout:60000});
    await pg.waitForTimeout(1500);
    const el=await pg.$('#g');
    await el.screenshot({path:`${S}/p${String(n).padStart(2,'0')}.png`});
    console.log('wrote', `${S}/p${String(n).padStart(2,'0')}.png`);
    await pg.close();
  }
  await b.close();
})();
