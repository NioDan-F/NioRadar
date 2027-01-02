'use strict';
// Usage: node tests/reader.cjs http://127.0.0.1:4349/ (requires Playwright)
const {chromium} = require('playwright');
const assert = require('node:assert/strict');

async function test(browser, url, server) {
  const context = await browser.newContext({viewport:{width:390,height:820},timezoneId:'America/Los_Angeles'});
  const p = await context.newPage();
  p.setDefaultTimeout(8000);
  const errors = [];
  p.on('pageerror', err => errors.push(err.message));
  const click = sel => p.locator(sel).first().click();
  const label = sel => p.locator(sel).first().innerText();
  const view = sel => p.locator(sel).first().waitFor({state:'visible'});
  const closeReader = async () => {
    await click('#closeStory');
    await p.waitForFunction(() => !location.hash.startsWith('#tin/'));
  };
  assert.equal((await p.goto(url)).status(),200);
  await view('#openBrief');
  const info = await p.evaluate(() => ({
    total: news.items.length, groups: new Set(news.items.map(x=>x.event)).size,
    sources:new Set(news.items.map(x=>x.source)).size,
    translated:news.items.filter(x=>x.originalLang==='en').length,
    complete:news.items.every(x=>x.vi && x.summary.length >= 3 && /^https:\/\//.test(x.url)),
    date:new Date(news.updated * 1000).toISOString()
  }));
  assert.ok(info.complete);
  assert.equal(parseInt(await label('#count')),info.groups);
  console.log('Edition',info);
  if (await p.evaluate(()=>!!edition.catalog)) {
    for (const section of ['tools','repos','models','week']) {
      await click('#explore [data-section="'+section+'"]');
      await view('#discoverTitle');
      assert.ok(await p.evaluate(()=>document.querySelector('#discoverItems').scrollWidth <= document.querySelector('#discoverItems').clientWidth+1));
      if (section==='tools') assert.ok(await p.locator('#discoverItems a').count()>=5);
      if (section==='week' && await p.locator('#discoverItems button').count()) {
        await click('#discoverItems button');
        await view('#readerTitle');
        await closeReader();
      }
      await click('#closeDiscover');
    }
  }
  await p.selectOption('#company','Google');
  assert.ok(await p.evaluate(()=>results.every(x=>brands.Google.test(searchable(x)))));
  await p.selectOption('#company','');
  await p.evaluate(()=>{
    sessionStorage.removeItem('radarVisit');
    localStorage.setItem('radarPrevious',JSON.stringify(feed.slice(1).map(x=>x.id)));
  });
  await p.reload();
  await view('#sinceVisit');
  await p.reload();
  await click('#sinceVisit');
  assert.ok(await p.evaluate(()=>results.length===1 && results[0].id===feed[0].id));
  await click('#sinceVisit');
  for (const width of [320,360,375,390,412,600,768,920,1024,1440]) {
    await p.setViewportSize({width,height:810});
    assert.ok(await p.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth), 'overflow '+width);
  }
  await p.setViewportSize({width:390,height:810});
  await click('#forYou');
  assert.equal(await p.inputValue('#sort'),'personal');
  await click('#forYou');
  await click('#dayTrends');
  assert.match(await label('#insightTitle'),/24 giờ/);
  await click('#closeInsights');
  await click('#openBrief');
  await view('#briefList button');
  const size = await p.locator('#briefList button').count();
  assert.ok(size > 0 && size <= 5);
  await click('#briefList button');
  await view('#points li');
  const first = await label('#readerTitle');
  assert.equal(first,await label('#lead'));
  assert.ok((await p.locator('#original').getAttribute('href')).startsWith('https://'));
  assert.ok(await p.evaluate(() => document.querySelector('#original').getBoundingClientRect().bottom <= innerHeight));
  const deepLink=p.url();
  assert.match(deepLink,/#tin\/[a-f\d]{16}$/);
  await click('#fontSize');
  await click('#saveStory');
  if (size > 1) {
    await p.keyboard.press('ArrowRight');
    assert.notEqual(await label('#readerTitle'),first);
    await click('#earlier');
  }
  await closeReader();
  await click('#closeBrief');
  await click('#stats');
  assert.match(await label('.metric'),/^[1-9]/);
  await click('#closeInsights');
  const other = await context.newPage();
  await other.goto(url);
  const readId = await other.evaluate(()=>{
    const x = feed.find(x=>!wasRead.has(x.id));
    openReader(x);
    return x.id;
  });
  await p.waitForFunction(id=>wasRead.has(id),readId);
  await other.close();
  await click('#saved');
  assert.equal(await label('.headline'),first);
  await p.reload();
  await click('#saved');
  assert.equal(await label('.headline'),first);
  await click('.headline');
  assert.equal(await p.locator('#fontSize').getAttribute('aria-pressed'),'true');
  await p.goBack();
  await p.locator('#reader').waitFor({state:'hidden'});
  const [download] = await Promise.all([p.waitForEvent('download'),click('#backup')]);
  const backupFile = await download.path();
  await click('article .save');
  await view('#empty');
  await p.setInputFiles('#backupFile',backupFile);
  assert.equal(await label('.headline'),first);
  await p.setInputFiles('#backupFile',backupFile);
  await p.waitForFunction(()=>document.querySelector('#toast').textContent.includes('thêm 0 bài'));
  await p.setInputFiles('#backupFile',{name:'invalid.json',mimeType:'application/json',buffer:Buffer.from('{}')});
  await p.waitForFunction(()=>document.querySelector('#toast').textContent.includes('không hợp lệ'));
  assert.equal(await label('.headline'),first);
  await click('#saved');
  await click('#unread');
  assert.ok(!(await p.locator('.headline').allInnerTexts()).includes(first));
  await click('#unread');
  await click('#today');
  const today=await p.evaluate(()=>results.every(x=>localDay(x.date)===currentDay()));
  assert.ok(today);
  await click('#today');
  await click('#following');
  await p.fill('#newWord','NVIDIA, Nvidia, TSMC');
  await click('#saveWords');
  assert.equal(await p.evaluate(()=>watched.length),2);
  assert.equal(await p.evaluate(()=>results.every(matchesWatch)),true);
  await click('#following');
  await click('#openSearch');
  await p.fill('#query','sdfxy987noresults');
  await view('#empty');
  await click('#clear');
  await click('#chooseSource');
  await click('#directoryList button');
  assert.ok(await p.evaluate(()=>results.every(x=>x.source===source)));
  await click('#active button');
  await click('[data-topic="Chip"]');
  assert.ok(await p.evaluate(()=>results.length>0 && results.every(x=>x.tags.includes('Chip'))));
  await click('[data-topic=""]');
  await p.selectOption('#lang','en');
  assert.ok(await p.evaluate(()=>results.length===distinctEvents(feed.filter(x=>x.originalLang==='en')).length && results.every(hasSummary) && results.every(x=>x.originalLang==='en')));
  const translatedStory = await p.evaluate(() => results.find(x=>x.english && x.source !== 'ExtremeTech')?.url);
  if (translatedStory) {
    await p.evaluate(url=>openReader(results.find(x=>x.url===url)), translatedStory);
    await view('#translatedArticle');
    const vi = await label('#readerTitle');
    await click('#bilingual');
    assert.equal(await label('#readerTitle'),await p.evaluate(()=>openStory.english.title));
    await click('#bilingual');
    assert.equal(await label('#readerTitle'),vi);
    await click('#listen');
    assert.ok(await p.evaluate(()=>$('audioNote').textContent || $('listen').textContent==='Dừng đọc'));
    const tr = new URL(await p.locator('#translatedArticle').getAttribute('href'));
    assert.equal(tr.host,'translate.google.com');
    assert.equal(tr.searchParams.get('tl'),'vi');
    assert.equal(tr.searchParams.get('u'),translatedStory);
    assert.equal(await p.locator('#original').getAttribute('href'),translatedStory);
    await closeReader();
  }
  await p.selectOption('#lang','');
  await p.selectOption('#sort','new');
  assert.equal(parseInt(await label('#count')),info.total);
  if (info.total>12) { await click('#more'); assert.ok(await p.locator('article').count()>12); }
  await p.selectOption('#sort','hot');
  await click('#theme');
  await p.goto(deepLink);
  await view('#reader');
  assert.equal(await label('#readerTitle'),first);
  await closeReader();
  if(await p.locator('article .also').count()){
    await click('article:has(.also) .headline');
    const primary=await label('#readerTitle');
    await click('#otherReports button');
    assert.notEqual(await label('#readerTitle'),primary);
    await closeReader();
  }
  await click('#refresh');
  await p.waitForFunction(()=>!document.querySelector('#refresh').disabled);
  console.log('Refresh',await label('#toast'));
  await p.waitForFunction(()=>navigator.serviceWorker.controller!==null,null,{timeout:30000});
  // Chrome may still let a service worker reach loopback in offline emulation.
  if (server) {
    const stopped = require('node:events').once(server,'exit');
    server.kill();
    await stopped;
  }
  await context.setOffline(true);
  await p.reload();
  await view('#editionStatus');
  await view('#lead');
  await click('#saved');
  assert.equal(await label('.headline'),first);
  await click('.headline');
  await view('#points li');
  await closeReader();
  await click('#saved');
  await click('#refresh');
  await p.waitForFunction(()=>!document.querySelector('#refresh').disabled);
  assert.match(await label('#toast'),/Chưa tải được/);
  await p.evaluate(()=>{
    // First moments of the next day in Vietnam, while the browser is in the US.
    const afterMidnight = (localDay(updated)+1)*86400 - 7*3600 + 5;
    Date.now = () => afterMidnight*1000;
    render();
  });
  assert.doesNotMatch(await label('#featureName'), /hôm nay/i);
  await click('#today');
  assert.equal(parseInt(await label('#count')),0);
  assert.deepEqual(errors,[]);
  console.log('PASS: layout, reader, bookmarks, filters, deep links, offline mode');
  await context.close();
}

(async()=>{
  const browser=await chromium.launch({channel:process.env.CHANNEL || undefined,headless:true});
  const url = process.argv[2] || 'http://127.0.0.1:4349/';
  const server = process.argv[2] ? null : require('node:child_process').spawn('python',
    ['-m','http.server','4349','--bind','127.0.0.1','--directory','site'],{stdio:'ignore'});
  try {
    if (server) {
      for (let i=0; i<50; i++) {
        if (await fetch(url).then(r=>r.ok).catch(()=>false)) break;
        await new Promise(resolve=>setTimeout(resolve,100));
      }
    }
    await test(browser,url,server);
  } finally {server?.kill(); await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
