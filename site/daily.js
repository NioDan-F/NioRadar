'use strict';

// Quick filters only affect this device. Keep full saved stories, but only keys for read history.
function stringList(key, max) {
  try {
    const list = JSON.parse(read(key));
    return list.filter(value => typeof value === 'string' && value.trim()).slice(-max);
  } catch { return []; }
}

const wasRead = new Set(stringList('radarRead', 1000));
let watched = stringList('radarWords', 20);
let onlyToday = false, onlyUnread = false, following = false;
let sinceVisit = false;
const previousIds = visitBaseline(stringList('radarPrevious', 400));
const newArrival = item => previousIds.size > 0 && !previousIds.has(item.id);
function recordVisit() {
  if (feed.length && updated >= Number(read('radarLastEdition') || 0)) {
    if (write('radarPrevious', JSON.stringify(feed.map(x => x.id)))) {
      write('radarLastEdition', String(updated));
    }
  }
}
recordVisit();
const brands = {
  Meta: /\b(meta|llama)\b/,
  Mistral: /\bmistral\b/,
  'Hugging Face': /\bhugging face\b/,
  OpenAI: /\b(openai|chatgpt|codex|gpt)\b/,
  Anthropic: /\b(anthropic|claude)\b/,
  Google: /\b(google|deepmind|gemini|alphabet)\b/,
  NVIDIA: /\b(nvidia|geforce|cuda)\b/,
  AMD: /\b(amd|ryzen|radeon|epyc)\b/,
  Intel: /\b(intel|xeon)\b/,
  TSMC: /\b(tsmc|taiwan semiconductor manufacturing)\b/,
  Microsoft: /\b(microsoft|azure|copilot)\b/,
  Apple: /\b(apple|iphone|macbook|ipad)\b/
};
$('company').onchange = () => jump();
$('sinceVisit').onclick = () => { sinceVisit = !sinceVisit; jump(); };
let draft = [];
const currentDay = () => localDay(Math.floor(Date.now() / 1000));
const searchIndex = new WeakMap();
function searchable(item) {
  if (!searchIndex.has(item)) {
    searchIndex.set(item, normalize([item.title, item.source, ...(hasSummary(item) ? item.summary : [])].join(' ')));
  }
  return searchIndex.get(item);
}

function matchesWatch(item) {
  // Match whole terms: "AMD" must not match "AMDocs", "AI" must not match "ai".
  const text = ' ' + searchable(item).replace(/[^a-z0-9]+/g, ' ') + ' ';
  return watched.some(word => {
    if (normalize(word) === 'ai') return item.tags.includes('AI');
    const phrase = normalize(word).replace(/[^a-z0-9]+/g, ' ').trim();
    return phrase && text.includes(' ' + phrase + ' ');
  });
}
function quickMatch(item) {
  const company = $('company').value;
  return matchInsight(item) && (!company || brands[company].test(searchable(item)))
    && (!sinceVisit || newArrival(item))
    && (!onlyToday || localDay(item.date) === currentDay())
    && (!onlyUnread || !wasRead.has(item.id || item.url))
    && (!following || matchesWatch(item));
}

function paintQuickFilters() {
  const arrivals = feed.filter(newArrival).length;
  $('sinceVisit').hidden = inSaved || (!arrivals && !sinceVisit);
  $('sinceVisit').textContent = 'Từ lần trước · ' + arrivals;
  $('sinceVisit').setAttribute('aria-pressed', sinceVisit);
  $('company').classList.toggle('changed', !!$('company').value);
  $('forYou').hidden = inSaved;
  $('forYou').setAttribute('aria-pressed', $('sort').value==='personal');
  $('today').setAttribute('aria-pressed', onlyToday);
  $('unread').setAttribute('aria-pressed', onlyUnread);
  $('following').setAttribute('aria-pressed', following);
  $('following').title = watched.length ? watched.join(' · ') : 'Chọn từ khóa muốn theo dõi';
  $('editWords').hidden = !watched.length;
}

$('forYou').onclick = () => {
  $('sort').value = $('sort').value==='personal' ? 'hot' : 'personal';
  jump();
};
$('today').onclick = () => { onlyToday = !onlyToday; jump(); };
$('unread').onclick = () => { onlyUnread = !onlyUnread; jump(); };
$('following').onclick = () => {
  if (!watched.length) return editWords();
  following = !following;
  jump();
};
function editWords() {
  draft = [...watched];
  $('newWord').value = '';
  $('newWord').setCustomValidity('');
  drawWords();
  $('watch').showModal();
}
function drawWords() {
  const words = draft.map((word, index) => {
    const button = node('button', '', word);
    button.setAttribute('aria-label', 'Bỏ ' + word);
    button.append(icon('close'));
    button.onclick = () => { draft.splice(index, 1); drawWords(); };
    return button;
  });
  $('chosenWords').replaceChildren(...words);
  const suggestions = ['OpenAI','Anthropic','NVIDIA','TSMC','AMD','Intel','ASML','Gemini','RISC-V','Vi mạch','GPU','Robot'];
  $('wordIdeas').replaceChildren(...suggestions.filter(word => !draft.some(s => normalize(s) === normalize(word))).map(word => {
    const button = node('button', '', '+ ' + word);
    button.onclick = () => { addWords(word); };
    return button;
  }));
  $('saveWords').textContent = draft.length ? 'Xem tin theo dõi' : 'Bỏ theo dõi tất cả';
  $('saveWords').disabled = !draft.length && !watched.length && !$('newWord').value.trim();
}
function addWords(input) {
  const next = [...draft];
  for (const word of input.split(',').map(s => s.trim()).filter(Boolean)) {
    if (!/[a-z0-9]/i.test(normalize(word))) {
      $('newWord').setCustomValidity('Nhập từ khóa có chữ hoặc số.');
      return $('newWord').reportValidity();
    }
    if (!next.some(s => normalize(s) === normalize(word))) next.push(word);
  }
  if (next.length > 20) {
    $('newWord').setCustomValidity('Bạn có thể theo dõi tối đa 20 từ khóa.');
    return $('newWord').reportValidity();
  }
  $('newWord').setCustomValidity('');
  draft = next;
  drawWords();
  return true;
}
$('editWords').onclick = editWords;
$('newWord').oninput = () => { $('newWord').setCustomValidity(''); drawWords(); };
$('watchForm').onsubmit = e => {
  e.preventDefault();
  if (addWords($('newWord').value)) $('newWord').value = '';
};
$('saveWords').onclick = () => {
  if (!addWords($('newWord').value)) return;
  watched = [...draft];
  $('watch').close();
  if (!write('radarWords', JSON.stringify(watched))) notify('Từ khóa chỉ dùng trong phiên này.');
  resetFilters(false);
  $('lang').value = inSaved ? '' : preferredLanguage();
  following = !!watched.length;
  jump();
};
$('closeWatch').onclick = () => $('watch').close();

// Readers can still find alternate reports via the reader, source, search, or date sort.
function distinctEvents(items) {
  const seen = new Set();
  return items.filter(item => {
    const id = item.event || item.url;
    if (seen.has(id)) return false;
    seen.add(id);
    return true;
  });
}

function relatedTo(item) {
  return item.event ? feed.filter(x => x.event === item.event && x.url !== item.url) : [];
}
function decorateRow(row, content, item) {
  row.dataset.key = item.id || item.url;
  row.classList.toggle('seen', wasRead.has(row.dataset.key));
  const others = relatedTo(item);
  if (others.length) {
    const extra = node('div', 'also');
    extra.append(icon('layers'), node('span', '', 'Cùng sự kiện · ' + others.length + ' bài khác'));
    content.append(extra);
  }
}

function dailyHighlights(rows) {
  const now = Date.now() / 1000;
  const ordered = distinctEvents([...rows].sort(byHeat));
  let pool = ordered.filter(x => localDay(x.date) === currentDay());
  const hour = Math.floor(now / 3600 + 7) % 24;
  let label = hour < 12 ? 'Bản tin sáng' : hour < 18 ? 'Bản tin chiều' : 'Bản tin tối';
  const recent = pool.filter(x => now - x.date <= 6 * 3600);
  if (recent.length >= 5) pool = recent;
  if (!pool.length) {
    pool = ordered.filter(x => now - x.date <= day);
    label = 'Nổi bật 24 giờ qua';
  }
  if (!pool.length) {
    pool = ordered;
    label = 'Nổi bật gần đây';
  }
  // Reserve space for both beats when there is coverage of both.
  // Avoid letting a burst of stories from one source dominate the daily briefing.
  const selected = [];
  const publishers = new Set();
  for (const story of pool) {
    if (publishers.has(story.source)) continue;
    selected.push(story);
    publishers.add(story.source);
    if (selected.length === 5) break;
  }
  for (const story of pool) {
    if (selected.length === 5) break;
    if (!selected.includes(story)) selected.push(story);
  }
  for (const topic of ['AI','Chip']) {
    if (!selected.some(x => x.tags.includes(topic))) {
      const candidate = pool.find(x => x.tags.includes(topic));
      if (candidate) selected[selected.length - 1] = candidate;
    }
  }
  $('featureName').textContent = $('briefTitle').textContent = label;
  $('openBrief').querySelector('span').textContent = 'Đọc nhanh ' + selected.length + ' tin';
  return selected;
}
$('openBrief').onclick = () => {
  $('briefAudio').textContent = '';
  $('briefDate').textContent = 'Kiểm tra nguồn lúc ' + formatTime(updated) + ' · Theo độ mới và số nguồn đưa tin';
  $('briefList').replaceChildren(...highlights.map((item,i) => {
    const box = node('section');
    const b = node('button', '', item.title);
    b.onclick = () => openReader(item, highlights);
    b.setAttribute('aria-haspopup','dialog');
    box.append(node('strong', '', String(i+1).padStart(2, '0')), byline(item), b, node('p', '', item.summary?.[0]));
    return box;
  }));
  $('brief').showModal();
  $('brief').querySelector('.scroll').scrollTop = 0;
};
$('closeBrief').onclick = () => $('brief').close();
for (const dialog of [$('brief'), $('watch')]) {
  dialog.onclick = e => {
    if (e.target !== dialog) return;
    const r = dialog.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) dialog.close();
  };
}

let queue = [], current = 0;
const storyHash = item => '#tin/' + item.id;
function prepareStory(item, items, fromHistory) {
  queue = items;
  current = queue.findIndex(x => x.url === item.url);
  $('earlier').disabled = current <= 0;
  $('later').disabled = current < 0 || current >= queue.length - 1;
  $('readerStatus').hidden = true;
  $('toast').hidden = true;
  const others = relatedTo(item).sort((a,b)=>a.date-b.date);
  $('related').hidden = !others.length;
  const timeline = [item,...others].sort((a,b)=>a.date-b.date);
  $('otherReports').replaceChildren(...timeline.map(x => {
    if (x===item) return node('div','currentEvent',formatTime(x.date)+' · Đang đọc · '+x.source);
    const b = node('button');
    b.append(avatar(x.source), node('span','',formatTime(x.date)+' · '+publisher(x.source) + ' · ' + x.title), icon('arrow'));
    b.onclick = () => openReader(x, timeline);
    return b;
  }));
  const id = item.id || item.url;
  for (const key of stringList('radarRead',1000)) wasRead.add(key);
  wasRead.delete(id);
  wasRead.add(id);
  while (wasRead.size > 1000) wasRead.delete(wasRead.values().next().value);
  write('radarRead', JSON.stringify([...wasRead]));
  for (const row of $('list').children) if (row.dataset.key === id) row.classList.add('seen');
  if (!fromHistory && location.protocol !== 'file:' && item.id) {
    const state = {radar:true};
    if (openStory) history.replaceState(history.state, '', storyHash(item));
    else history.pushState(state, '', storyHash(item));
  }
}

function endStory() {
  if (location.hash.startsWith('#tin/')) {
    if (history.state?.radar) history.back();
    else history.replaceState(null, '', location.pathname + location.search);
  }
  if (onlyUnread || $('sort').value==='personal' || insightFilter?.stats) render(false);
}
function followLink() {
  if (!location.hash.startsWith('#tin/')) {
    if ($('reader').open) $('reader').close();
    return;
  }
  const item = [...feed, ...saved].find(x => x.id && storyHash(x) === location.hash);
  if (item) openReader(item, results.includes(item) ? results : [item], true);
  else notify('Bài này đã ra khỏi bản tin hiện tại.');
}
window.addEventListener('hashchange', followLink);
$('permalink').onclick = async () => {
  const canLink = location.protocol !== 'file:' && openStory.id && feed.some(x => x.url === openStory.url);
  const url = canLink ? new URL(storyHash(openStory), location.href).href : openStory.url;
  try {
    await navigator.clipboard.writeText(url);
    notify(canLink ? 'Đã sao chép liên kết tóm tắt' : 'Đã sao chép liên kết gốc');
  } catch {
    notify('Chưa sao chép được. Bạn có thể dùng thanh địa chỉ.');
  }
};
function fontSize(large) {
  $('fontSize').setAttribute('aria-pressed', large);
  $('reader').classList.toggle('large', large);
}
fontSize(read('radarFont') === 'large');
$('fontSize').onclick = () => {
  const large = !$('reader').classList.contains('large');
  fontSize(large);
  write('radarFont', large ? 'large' : 'normal');
};
$('earlier').onclick = () => { if (current > 0) openReader(queue[current-1], queue); };
$('later').onclick = () => { if (queue[current+1]) openReader(queue[current+1], queue); };
$('reader').addEventListener('keydown', e => {
  if (e.ctrlKey || e.altKey || e.metaKey) return;
  if (e.key === 'ArrowLeft') $('earlier').click();
  if (e.key === 'ArrowRight') $('later').click();
});
$('backTop').onclick = () => window.scrollTo(0, 0);
window.addEventListener('scroll', () => { $('backTop').hidden = window.scrollY < 900; }, {passive:true});

function editionStatus() {
  const status = $('editionStatus');
  const trigger = {schedule:'Theo lịch',push:'Sau thay đổi mã',workflow_dispatch:'Chạy thủ công'};
  $('editionClock').textContent = updated ? 'Kiểm tra nguồn lúc '+formatTime(updated)+' · '+(trigger[edition.trigger]||'Bản lưu')+' · Lịch dự kiến mỗi 2 giờ, phút 17 của giờ lẻ (VN)' : '';
  const stale = updated && Date.now() / 1000 - updated > 3 * 3600;
  const quiet = feed.length && Date.now() / 1000 - feed[0].date > day;
  status.hidden = navigator.onLine && !stale && !quiet;
  if (navigator.onLine && quiet && !stale) {
    status.textContent = 'Đã kiểm tra nguồn nhưng chưa có bài mới trong 24 giờ qua.';
    return;
  }
  status.textContent = navigator.onLine
    ? 'Bản tin đã hơn 3 giờ chưa cập nhật. Nhấn Làm mới để kiểm tra.'
    : 'Đang ngoại tuyến. Bạn vẫn có thể đọc tóm tắt và các bài đã lưu.';
}
const briefSlot = () => Math.floor((Date.now() / 3600000 + 7) / 6);
let renderDay = briefSlot();
let lastCheck = Date.now();
function checkEdition() {
  editionStatus();
  if (document.hidden || document.querySelector('dialog[open]')) return;
  if (briefSlot() !== renderDay) {
    renderDay = briefSlot();
    renderTrends();
    render(false);
  }
  if (navigator.onLine && location.protocol !== 'file:' && Date.now() - lastCheck >= 15 * 60000) {
    lastCheck = Date.now();
    refresh(true);
  }
}
window.addEventListener('offline', editionStatus);
window.addEventListener('online', () => { lastCheck = 0; checkEdition(); });
document.addEventListener('visibilitychange', checkEdition);
setInterval(checkEdition, 60000);

syncBookmarks();
updateStamp();
paintTheme();
drawRadar($('radar'));
renderTrends();
render();
followLink();
if ('serviceWorker' in navigator && location.protocol !== 'file:') {
  navigator.serviceWorker.register('./sw.js', {updateViaCache:'none'}).catch(() => console.info('Chưa bật được chế độ ngoại tuyến.'));
}

// Backup is local and additive. Avoid importing arbitrary HTML, URLs or executable content.
const publishers = new Map([
  ['Hugging Face','huggingface.co'], ['Microsoft Research','microsoft.com'], ['Intel','intc.com'],
  ['Meta AI','about.fb.com'], ['TSMC','pr.tsmc.com'], ['Mistral AI','mistral.ai'], ['arXiv','arxiv.org'],
  ['Anthropic','anthropic.com'], ['OpenAI','openai.com'],
  ['Google DeepMind','deepmind.google'], ['AMD','ir.amd.com'],
  ['VnExpress','vnexpress.net'], ['GenK','genk.vn'], ['VOV','vov.vn'], ['Znews','znews.vn'],
  ['Dân trí','dantri.com.vn'], ['Tuổi Trẻ','tuoitre.vn'], ['Thanh Niên','thanhnien.vn'],
  ['TechCrunch','techcrunch.com'], ['NVIDIA','blogs.nvidia.com'], ['ExtremeTech','extremetech.com'],
  ['Tom’s Hardware','tomshardware.com'], ['Semiconductor Engineering','semiengineering.com']
]);
function validBookmark(x) {
  const host = new URL(x.url).hostname.replace(/^www\./, '');
  const expected = publishers.get(x.source);
  // Some bookmarks from the first release point at the Google News aggregator.
  if ((host !== expected && host !== 'news.google.com') || new URL(x.url).port) return false;
  if (!['vi','en',undefined].includes(x.originalLang) || typeof x.vi !== 'boolean') return false;
  if (x.url.length > 4096 || x.source.length > 80 || x.title.length > 1024 ||
      !Number.isSafeInteger(x.date) || x.date <= 0 || x.date * 1000 > Date.now() + 86400000 ||
      !x.tags.length || !x.tags.every(t => ['AI','Chip'].includes(t))) return false;
  if (x.summary && (!hasSummary(x) || x.summary.length > 4 || x.summary.some(s => s.length > 1500))) return false;
  return [x.id,x.event].every(key => key === undefined || (typeof key === 'string' && /^[a-f0-9]{16}$/.test(key)));
}
$('backup').onclick = () => {
  const blob = new Blob([JSON.stringify({format:'NioRadar/1',saved})], {type:'application/json'});
  const a = node('a');
  a.href = URL.createObjectURL(blob);
  a.download = 'NioRadar-' + new Date().toISOString().slice(0,10) + '.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 30000);
};
$('restore').onclick = () => $('backupFile').click();
$('backupFile').onchange = async event => {
  const file = event.target.files[0];
  event.target.value = '';
  if (!file) return;
  if (file.size > 8 * 1024 * 1024) return notify('Tệp vượt quá 8 MB.');
  try {
    const backup = JSON.parse(await file.text());
    if (backup.format !== 'NioRadar/1' || !Array.isArray(backup.saved)) throw new Error();
    const items = stories(backup.saved);
    if (!items.length || items.length !== backup.saved.length || !items.every(validBookmark)) throw new Error();
    const before = bookmarks();
    const next = stories([...before,...items]);
    if (!write('radarSaved',JSON.stringify(next))) return notify('Không đủ chỗ để nhập. Bài cũ vẫn được giữ.');
    syncBookmarks();
    navigate(true);
    notify('Đã thêm ' + (next.length - before.length) + ' bài vào mục Đã lưu');
  } catch {
    notify('Tệp sao lưu không hợp lệ. Bài đã lưu vẫn được giữ.');
  }
};
