/* Pre-race fan journey: actual sessions, no future result, and event-scoped tyre rules. */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const {surface}=require('./app_surface.cjs');
const {choose}=require('./sidebar_navigation.cjs');
const {selectComboboxOption}=require('./select_combobox.cjs');
const [base,output]=process.argv.slice(2);assert(base&&output);
const root=path.resolve(process.env.PITWALL_SOURCE_ROOT||path.join(__dirname,'../../distribuicao/pitwall-dashboard'));
const state=JSON.parse(fs.readFileSync(path.join(root,'frontend_assets/operacao_fim_semana.json')));
const version=fs.readFileSync(path.join(root,'VERSION'),'utf8').trim();
assert.deepEqual([state.temporada,state.rodada,state.circuito_id],[2026,22,'losail']);
const race=state.sessoes.find(s=>s.nome==='Race'),qualifying=state.sessoes.find(s=>s.nome==='Qualifying');
assert(!race.encerramento_observado_utc&&!race.tempos?.length);
assert.equal(qualifying.tempos.length,22);assert.equal(qualifying.estado,'dados_recebidos');
const out=path.resolve(output);fs.mkdirSync(out,{recursive:true});
const report={schema:'pitwall-qatar-pre-race-browser-v1',base,version,identity:[2026,22,'losail'],cases:[],status:'in_progress'};
function save(){fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');}
function requestsRerun(payload){
 const b=Buffer.isBuffer(payload)?payload:Buffer.from(payload);let i=0;
 function uint(){let n=0,s=0,v;do{assert(i<b.length&&s<=49);v=b[i++];n+=(v&127)*2**s;s+=7;}while(v&128);return n;}
 while(i<b.length){const tag=uint(),field=Math.floor(tag/8),wire=tag%8;if(field===11)return true;
  if(wire===0)uint();else if(wire===1)i+=8;else if(wire===2){const n=uint();i+=n;}else if(wire===5)i+=4;else return false;}
 return false;
}
async function settled(app){
 await app.evaluate(()=>window.preRaceSettledAt=0);
 await app.waitForFunction(()=>{
  const ready=document.querySelector('.stApp')?.dataset.testScriptState==='notRunning'&&
   document.querySelector('.st-key-pw-sidebar-menu details')?.dataset.pwReady==='true';
  if(!ready){window.preRaceSettledAt=0;return false;}
  window.preRaceSettledAt ||= performance.now();return performance.now()-window.preRaceSettledAt>350;
 },null,{timeout:60000});
 assert.equal(await app.locator('[data-testid=stException]').count(),0);
 assert.equal(await app.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
 const query=await app.evaluate(()=>Object.fromEntries(new URL(location.href).searchParams));
 assert.equal(query.gp,'22');assert.equal(query.temporada,'2026');
}
async function run(){
 const pw=require(process.env.PLAYWRIGHT_MODULE||'playwright');
 try{for(const engine of ['chromium','webkit']){
  const browser=await pw[engine].launch({headless:true});
  try{for(const width of [1440,390])for(const lang of ['pt','en']){
   const context=await browser.newContext({viewport:{width,height:1000},isMobile:width===390,hasTouch:width===390});
   const page=await context.newPage(),errors=[];page.on('pageerror',e=>errors.push(e.message));
   let reruns=0;
   page.on('websocket',ws=>{if(ws.url().includes('_stcore/stream'))ws.on('framesent',event=>{if(requestsRerun(event.payload))reruns++;});});
   const row={engine,width,lang,started_at_utc:new Date().toISOString(),status:'failed'};report.cases.push(row);
   try{
    await page.goto(base+'/?'+new URLSearchParams({tela:'Corridas',temporada:2026,gp:22,lang}),{waitUntil:'domcontentloaded'});
    const app=await surface(page,base);
    await app.getByText('v'+version,{exact:true}).first().waitFor({timeout:60000});await settled(app);
    assert.equal(await app.locator('.pw-postcard[data-place=losail]').count(),1);
    assert.equal(await app.locator('.fan-podium-place').count(),0);
    await choose(app,'sessions');
    const select=app.locator('.st-key-acervo_2026_22_sessao_tempos').getByRole('combobox');
    await select.waitFor({timeout:60000});
    await selectComboboxOption(app,select,lang==='pt'?'Classificação':'Qualifying');
    await app.getByText(lang==='pt'
     ? 'Q1, Q2 e Q3 conservam as fases publicadas; ausência de tempo não é zero.'
     : 'Q1, Q2 and Q3 retain the published phases; a missing time is not zero.',{exact:true}).waitFor({timeout:60000});
    await settled(app);
    const downloadButton=app.locator('.st-key-acervo_2026_22_csv_tempos').getByRole('button',{includeHidden:true});
    const expander=app.locator('[data-testid=stExpander]').filter({has:downloadButton});
    if(!await expander.locator('details').evaluate(e=>e.open))await expander.locator('summary').click();
    await settled(app);
    const beforeDownload=reruns;
    const downloaded=page.waitForEvent('download');await downloadButton.click();
    const download=await downloaded;assert.equal(await download.failure(),null);
    const csv=fs.readFileSync(await download.path(),'utf8');
    fs.writeFileSync(path.join(out,`${engine}-${width}-${lang}-qualifying.csv`),csv);
    await page.waitForTimeout(700);row.download_reruns=reruns-beforeDownload;
    assert.equal(row.download_reruns,0,'Downloading the session CSV must preserve the current page');
    const lines=csv.trim().split(/\r?\n/);assert.equal(lines.length,23);
    assert(/Rafael.*CAMARA/i.test(csv));assert(!/Esteban.*OCON/i.test(csv));
    for(const driver of qualifying.tempos)assert(csv.toUpperCase().includes(driver.piloto.toUpperCase()),'Qualifying driver missing from export: '+driver.piloto);
    row.qualifying_rows_checked=22;
    await page.screenshot({path:path.join(out,`${engine}-${width}-${lang}-qualifying.png`)});
    await choose(app,'strategy');
    await app.getByText(lang==='pt'
     ? 'Catar 2026: C1 duro, C2 médio e C3 macio. Limite de 27 voltas por jogo de pneus; a prova exige pelo menos duas paradas, segundo a Pirelli.'
     : 'Qatar 2026: C1 Hard, C2 Medium and C3 Soft. Maximum 27 laps per tyre set; the race requires at least two stops, according to Pirelli.',{exact:true}).waitFor({timeout:60000});
    await settled(app);
    const link=app.getByRole('link',{name:lang==='pt'?'Comunicado da Pirelli · Catar 2026':'Pirelli statement · Qatar 2026',exact:true});
    assert.equal(await link.getAttribute('href'),'https://press.pirelli.com/mercedes-lock-out-front-row-at-lusail-where-tyre-wear-will-drive-strategy/');
    row.tyre_rules_verified=true;
    await app.locator('.stMain').evaluate(e=>e.scrollTop=0);
    await page.screenshot({path:path.join(out,`${engine}-${width}-${lang}-tyres.png`)});
    assert.deepEqual(errors,[]);row.observed_at_utc=new Date().toISOString();row.status='passed';
   }catch(error){row.error=String(error);await page.screenshot({path:path.join(out,`${engine}-${width}-${lang}-failed.png`)}).catch(()=>{});throw error;}
   finally{row.pageerrors=errors;save();await context.close();}
   console.log(JSON.stringify({engine,width,lang,status:row.status,qualifying_rows_checked:row.qualifying_rows_checked}));
  }}finally{await browser.close();}
 }}finally{report.completed_at_utc=new Date().toISOString();report.status=report.cases.length===8&&report.cases.every(c=>c.status==='passed')?'passed':'failed';save();}
 assert.equal(report.status,'passed');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
