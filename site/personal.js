'use strict';

// Keep the previous visit stable on reload. A returning tab starts a new visit
// after thirty minutes away. A fresh tab compares against the latest seen edition.
function visitBaseline(last) {
  try {
    const key = 'radarVisit';
    const prior = JSON.parse(sessionStorage.getItem(key));
    const baseline = prior && prior.ids?.length && Date.now() - prior.time < 1800000 && Array.isArray(prior.ids)
      ? prior.ids : last;
    const touch = () => sessionStorage.setItem(key, JSON.stringify({time:Date.now(),ids:baseline}));
    touch();
    window.addEventListener('pagehide', () => { if (sessionStorage.getItem(key)) touch(); });
    return new Set(baseline);
  } catch { return new Set(last); }
}

function topicsOf(item) {
  const topics = new Set(item.tags);
  for (const word of terms) if (mentions(item.title, word)) topics.add(word);
  for (const [brand, regex] of Object.entries(brands)) if (regex.test(searchable(item))) topics.add(brand);
  return [...topics];
}
function readingProfile() {
  const history = new Map([...saved,...feed].map(x=>[x.id || x.url,x]));
  const counts = new Map();
  let known = 0;
  for (const id of wasRead) {
    const x = history.get(id);
    if (!x) continue;
    known++;
    for (const topic of topicsOf(x)) counts.set(topic,(counts.get(topic)||0)+1);
  }
  return {counts, known};
}
function recommend(items) {
  const {counts,known} = readingProfile();
  const scored = items.map(item=>{
    const overlap = topicsOf(item).reduce((n,key)=>n + (counts.get(key)||0),0);
    const interest = Math.min(2,overlap / Math.max(1,known));
    const boost = (matchesWatch(item)?2:0) + interest;
    return {item, score: (1+boost) * (0.1 + heat(item)) * (wasRead.has(item.id||item.url) ? .12 : 1)};
  });
  return scored.sort((a,b)=>b.score-a.score || byHeat(a.item,b.item)).map(x=>x.item);
}
function syncHistory() {
  wasRead.clear();
  for (const id of stringList('radarRead',1000)) wasRead.add(id);
  if (!$('reader').open) render(false);
  else for (const row of $('list').children) row.classList.toggle('seen',wasRead.has(row.dataset.key));
  if ($('insights').open && $('insights').dataset.mode==='stats') showInsights('stats');
}
window.addEventListener('storage', e=>{
  if (e.key==='radarRead' || e.key===null) syncHistory();
});

function showInsights(mode) {
  const stats = mode==='stats';
  const dialog = $('insights');
  dialog.dataset.mode = mode;
  $('insightTitle').textContent = stats ? 'Thống kê đọc tin' : 'Xu hướng 24 giờ';
  const panel = $('insightContent');
  panel.replaceChildren();
  const rows = feed.filter(x=>x.date<=Date.now()/1000 && x.date>Date.now()/1000-day);
  const {counts,known} = stats ? readingProfile() : {counts:new Map(),known:rows.length};
  if (!stats) for (const x of rows) for (const key of topicsOf(x)) counts.set(key,(counts.get(key)||0)+1);
  panel.append(node('strong','metric',stats ? wasRead.size+' bài đã mở' : known+' bài trong 24 giờ'),
    node('p','',stats ? 'Lưu tối đa 1.000 bài trên thiết bị này. Sở thích dựa trên '+known+' bài còn trong bản tin hoặc mục đã lưu.'
      : 'Đếm mỗi chủ đề hoặc công ty một lần trong mỗi bài. Chọn một mục để xem tin.'));
  const top = [...counts].sort((a,b)=>b[1]-a[1]).slice(0,10);
  if (!top.length) panel.append(node('p','',stats?'Mở một bài để bắt đầu thống kê.':'Chưa có tin trong 24 giờ qua.'));
  for (const [key,count] of top) {
    const bar = node('button','meter');
    const track = node('span','track');
    const fill = node('span');
    fill.style.width = 100*count/top[0][1]+'%';
    track.append(fill);
    bar.append(node('span','',key),track,node('b','',count));
    bar.onclick = () => {
      dialog.close();
      inSaved = false;
      resetFilters(false);
      insightFilter = {key,stats};
      jump();
    };
    panel.append(bar);
  }
  if (!dialog.open) dialog.showModal();
}
let insightFilter = null;
function matchInsight(x) {
  if (!insightFilter) return true;
  const {stats,key} = insightFilter;
  return (stats ? wasRead.has(x.id||x.url) : x.date>Date.now()/1000-day && x.date<=Date.now()/1000)
    && topicsOf(x).includes(key);
}
$('stats').onclick = ()=>showInsights('stats');
$('dayTrends').onclick = ()=>showInsights('trends');
$('closeInsights').onclick = ()=>$('insights').close();

let speaking = null;
function stopSpeech() {
  if (!speaking) return;
  const button = speaking.button;
  speaking = null;
  speechSynthesis.cancel();
  button.textContent = button.dataset.label;
}
function listen(button, lines, lang, status) {
  const same = speaking?.button===button;
  stopSpeech();
  status.textContent = '';
  if (same) return;
  const voice = window.speechSynthesis?.getVoices().find(v=>v.localService && v.lang.toLowerCase().startsWith(lang));
  if (!voice || !window.SpeechSynthesisUtterance) {
    status.textContent = 'Thiết bị chưa có giọng đọc ngoại tuyến '+(lang==='vi'?'tiếng Việt.':'tiếng Anh.');
    return;
  }
  const token = speaking = {button};
  button.dataset.label = button.textContent;
  button.textContent = 'Dừng đọc';
  const parts = lines.flatMap(line=>line.match(/.{1,150}(?:\s+|$)|.{1,150}/gu)||[]);
  function next() {
    if (speaking!==token) return;
    if (!parts.length) return stopSpeech();
    const utterance = new SpeechSynthesisUtterance(parts.shift());
    utterance.lang = voice.lang;
    utterance.voice = voice;
    utterance.onend = next;
    utterance.onerror = () => {
      if (speaking!==token) return;
      stopSpeech();
      status.textContent = 'Không phát được giọng đọc trên thiết bị này.';
    };
    speechSynthesis.speak(utterance);
  }
  next();
}
window.speechSynthesis?.getVoices();
window.addEventListener('pagehide',stopSpeech);
$('brief').addEventListener('close',stopSpeech);
$('reader').addEventListener('close',stopSpeech);
$('listenBrief').onclick = ()=>listen($('listenBrief'),highlights.flatMap(x=>[x.title,x.summary[0]]),'vi',$('briefAudio'));
function readerTools(item) {
  stopSpeech();
  $('audioNote').textContent = '';
  const en = item.english;
  const toggle = $('bilingual');
  toggle.hidden = !(item.originalLang==='en' && typeof en?.title==='string' && Array.isArray(en.summary) && en.summary.length>=3 && en.summary.every(s=>typeof s==='string' && s.trim()) && en.summary.length===item.summary?.length);
  toggle.textContent = 'English';
  $('listen').hidden = !hasSummary(item);
  const attribution = $('attribution').textContent;
  let english = false;
  toggle.onclick = ()=>{
    stopSpeech();
    $('audioNote').textContent = '';
    english = !english;
    const data = english ? en : item;
    toggle.textContent = english ? 'Tiếng Việt' : 'English';
    $('readerTitle').textContent = data.title;
    $('intro').textContent = data.summary[0];
    $('points').replaceChildren(...data.summary.slice(1).map(s=>node('li','',s)));
    $('attribution').textContent = english ? 'Trích đoạn tiếng Anh từ '+item.source+
      (item.source==='arXiv' ? ' · Bản thảo có thể chưa qua phản biện.' : '') : attribution;
    for (const id of ['readerTitle','intro','points']) $(id).lang = english ? 'en' : 'vi';
  };
  for (const id of ['readerTitle','intro','points']) $(id).lang = 'vi';
  $('listen').onclick = ()=>{
    const data = english ? en : item;
    listen($('listen'),[data.title,...data.summary],english?'en':'vi',$('audioNote'));
  };
}
