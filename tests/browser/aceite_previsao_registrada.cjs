/* Verify all served probabilities against the stored presentation asset. No inference. */
const fs=require('node:fs'),path=require('node:path'),assert=require('node:assert/strict');
const crypto=require('node:crypto');
const {surface}=require('./app_surface.cjs');
const {reveal,closeCards}=require('./sidebar_navigation.cjs');
const {checkPlot}=require('./verificar_p1.cjs');
const [base,output,identityText]=process.argv.slice(2);
assert(base&&output&&identityText,'Usage: aceite_previsao_registrada.cjs URL OUTPUT YEAR:ROUND:CIRCUIT');
const [yearText,roundText,circuit]=identityText.split(':');
const year=Number(yearText),round=Number(roundText);
assert(year===2026&&Number.isInteger(round)&&round>=1&&round<=24&&circuit);
const root=path.resolve(process.env.PITWALL_SOURCE_ROOT||path.join(__dirname,'../../distribuicao/pitwall-dashboard'));
const bytes=fs.readFileSync(path.join(root,'frontend_assets/race_weekend.json'));
const asset=JSON.parse(bytes),version=fs.readFileSync(path.join(root,'VERSION'),'utf8').trim();
const races=asset.dados_2026.corridas.filter(r=>r.temporada===year&&r.rodada===round&&r.circuito_id===circuit);
assert.equal(races.length,1);const race=races[0];
assert.equal(race.estado_previsao,'previsao_registrada');
assert(/^[a-f0-9]{64}$/.test(race.emissao_sha256));
const rows=asset.dados_2026.previsoes.filter(r=>r.temporada===year&&r.rodada===round);
assert.equal(rows.length,22);assert.equal(new Set(rows.map(r=>r.piloto_id)).size,22);
assert(rows.every(r=>r.elegivel_previsao&&Number.isFinite(r.probabilidade_modelo)));
const expected=rows.map(r=>({id:r.piloto_id,name:r.piloto,probability:r.probabilidade_modelo}));
const favorites=rows.filter(r=>r.ranking_modelo<=3);assert.equal(favorites.length,3);
const native=JSON.parse(fs.readFileSync(path.join(root,'frontend_assets/operacao_fim_semana.json')));
const nativeEvent=[native,...(native.arquivo_eventos||[])].find(e=>e.temporada===year&&e.rodada===round&&e.circuito_id===circuit);
const nativeRace=nativeEvent?.sessoes.find(s=>s.nome==='Race');
const hasObservedRace=Boolean(nativeRace?.encerramento_observado_utc&&nativeRace.tempos?.length);
const deadline=process.env.PITWALL_ACCEPTANCE_DEADLINE_UTC;
function checkTime(){if(deadline)assert(Date.now()<Date.parse(deadline),'Actual acceptance deadline passed');}
checkTime();
const out=path.resolve(output);fs.mkdirSync(out,{recursive:true});
const report={schema:'pitwall-recorded-forecast-browser-v1',base,identity:[year,round,circuit],version,
 source_asset_sha256:crypto.createHash('sha256').update(bytes).digest('hex'),
 emission_sha256:race.emissao_sha256,acceptance_deadline_utc:deadline||null,
 protocol:'Fresh context for each engine, viewport and language; all 22 plotted values checked against stored probabilities; native cards revealed before details.',
 cases:[],status:'in_progress'};
function save(){fs.writeFileSync(path.join(out,'receipt.json'),JSON.stringify(report,null,2)+'\n');}
async function ready(app,lang){
 await app.getByText('v'+version,{exact:true}).first().waitFor({timeout:60000});
 await app.waitForFunction(lang=>document.documentElement.lang===lang&&
  document.querySelector('.stApp')?.dataset.testScriptState==='notRunning'&&
  document.querySelector('.st-key-pw-sidebar-menu details')?.dataset.pwReady==='true',lang,{timeout:60000});
 assert.equal(await app.locator('[data-testid=stException]').count(),0);
 assert.equal(await app.evaluate(()=>document.documentElement.scrollWidth>innerWidth+1),false);
}
async function run(){
 const pw=require(process.env.PLAYWRIGHT_MODULE||'playwright');
 try{for(const engine of ['chromium','webkit']){
  const browser=await pw[engine].launch({headless:true});
  try{for(const width of [1440,390])for(const lang of ['pt','en']){
   checkTime();
   const context=await browser.newContext({viewport:{width,height:1000},isMobile:width===390,hasTouch:width===390});
   const page=await context.newPage(),errors=[];
   page.on('pageerror',error=>errors.push(error.message));
   const row={engine,width,lang,started_at_utc:new Date().toISOString(),status:'failed'};report.cases.push(row);
   try{
    await page.goto(base+'/?'+new URLSearchParams({tela:'Previsões',temporada:year,gp:round,lang}),{waitUntil:'domcontentloaded'});
    const app=await surface(page,base);await ready(app,lang);
    assert.equal(await app.locator('.fan-forecast-context[data-forecast-state=recorded]').count(),1);
    const selected=await app.evaluate(()=>Object.fromEntries(new URL(location.href).searchParams));
    assert.equal(selected.gp,String(round));assert.equal(selected.temporada,String(year));assert.equal(selected.lang,lang);
    await reveal(app,lang);
    const cards=await app.locator('.pw-revealed-face .tarot-card').evaluateAll(nodes=>nodes.map(n=>({id:n.dataset.driverId,team:n.dataset.teamId,
     percent:n.closest('.pw-revealed-face').querySelector('.pw-tarot-prob strong').textContent})));
    assert.deepEqual(cards.map(c=>c.id).sort(),favorites.map(r=>r.piloto_id).sort());
    for(const card of cards){
     const source=favorites.find(r=>r.piloto_id===card.id);
     assert.equal(card.team,source.equipe_id);
     const percent=(source.probabilidade_modelo*100).toFixed(1).replace('.',lang==='pt'?',':'.')+'%';
     assert.equal(card.percent,percent);
    }
    row.cards=cards;
    await page.screenshot({path:path.join(out,`${engine}-${width}-${lang}-cards.png`)});
    await closeCards(app);await ready(app,lang);
    const expander=app.locator('[data-testid=stExpander] summary').filter({hasText:lang==='pt'?'Chances de pódio por piloto':'Podium chances by driver'});
    await expander.click();
    await app.locator('.js-plotly-plot').waitFor({timeout:30000});
    const traces=await app.locator('.js-plotly-plot').evaluateAll(nodes=>nodes.flatMap(n=>(n.data||[]).map(t=>({type:t.type,orientation:t.orientation,x:Array.from(t.x||[]),y:Array.from(t.y||[])}))));
    row.probabilities_checked=checkPlot(traces,expected);
    if(!hasObservedRace&&rows.every(r=>r.resultado_observado==null))assert.equal(await app.locator('.st-key-prediction-after').count(),0);
    await app.locator('.js-plotly-plot').scrollIntoViewIfNeeded();
    await page.screenshot({path:path.join(out,`${engine}-${width}-${lang}-probabilities.png`)});
    assert.deepEqual(errors,[]);checkTime();
    row.observed_at_utc=new Date().toISOString();row.status='passed';
   }catch(error){row.error=String(error);await page.screenshot({path:path.join(out,`${engine}-${width}-${lang}-failed.png`)}).catch(()=>{});throw error;}
   finally{row.pageerrors=errors;save();await context.close();}
   console.log(JSON.stringify({engine,width,lang,status:row.status,probabilities_checked:row.probabilities_checked}));
  }}finally{await browser.close();}
 }}finally{report.completed_at_utc=new Date().toISOString();report.status=report.cases.length===8&&report.cases.every(c=>c.status==='passed')?'passed':'failed';save();}
 assert.equal(report.status,'passed');
}
run().catch(error=>{console.error(error);process.exitCode=1;});
