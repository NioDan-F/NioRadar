const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const scope = 'https://example.org/NioRadar/';
const events = {};
let saved;
const cache = {
  match: async () => saved?.clone(),
  put: async (_, response) => {
    await new Promise(resolve => setTimeout(resolve, 10));
    saved = response;
  }
};
let incoming;
vm.runInNewContext(fs.readFileSync('site/sw.js','utf8'), {
  self:{registration:{scope}, addEventListener:(key,cb)=>events[key]=cb},
  URL, Request, Response, caches:{open:async()=>cache},
  fetch:async()=>incoming
});
const edition = updated => 'const news='+JSON.stringify({updated,items:[
  {url:'https://example.org/a',title:'AI',date:1,summary:['a','b','c']}
]});
function get(body, refresh=false) {
  incoming = body ? new Response(body) : null;
  let result;
  events.fetch({request:new Request(scope+'news.js'+(refresh?'?v=1':'')),
    waitUntil(){},respondWith(p){result=p;}});
  return result;
}
(async()=>{
  await get(edition(100));
  await Promise.all([get(edition(300)),get(edition(200))]);
  assert.equal(await saved.clone().text(),edition(300));
  for (const body of [null,'<html>',edition(50),'const news={"updated":900,"items":[{}]}']) {
    assert.equal((await get(body,true)).ok,false);
    assert.equal(await (await get(body)).text(),edition(300));
  }
  assert.equal(await (await get(edition(400),true)).text(),edition(400));
  console.log('PASS: concurrent refresh, rollback, invalid payload and offline fallback');
})();
