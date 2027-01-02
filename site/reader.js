'use strict';

const $ = id => document.getElementById(id);
const normalize = text => text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replaceAll('đ', 'd');
const pageSize = 12;
const day = 86400;
const localDay = seconds => Math.floor((seconds + 7 * 3600) / day);
const clock = new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', hour: '2-digit', minute: '2-digit' });
const calendar = new Intl.DateTimeFormat('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh', day: '2-digit', month: '2-digit' });
const publisher = name => name.replace(/^:+|:+$/g, '').trim() || name;

function node(tag, className, label) {
  const el = document.createElement(tag);
  if (className) el.className = className;
  if (label !== undefined) el.textContent = label;
  return el;
}

function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#i-' + name);
  svg.setAttribute('aria-hidden', 'true');
  svg.append(use);
  return svg;
}

function formatTime(t) {
  return clock.format(t * 1000) + ' · ' + calendar.format(t * 1000);
}

function timestamp(t) {
  const date = new Date(t * 1000);
  const minutes = Math.floor((Date.now() - date.getTime()) / 60000);
  let label = formatTime(t);
  if (date.getFullYear() !== new Date().getFullYear()) label = date.toLocaleDateString('vi-VN', {timeZone: 'Asia/Ho_Chi_Minh'});
  if (minutes >= 0 && minutes < 60) label = minutes ? minutes + ' phút trước' : 'Vừa xong';
  if (minutes >= 60 && minutes < 1440) label = Math.floor(minutes / 60) + ' giờ trước';
  const el = node('time', '', label);
  el.dateTime = date.toISOString();
  el.title = date.toLocaleString('vi-VN', { timeZone: 'Asia/Ho_Chi_Minh' });
  return el;
}

function read(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function write(key, value) {
  try { localStorage.setItem(key, value); return true; } catch { return false; }
}

function isWebAddress(link) {
  try {
    const url = new URL(link);
    return url.protocol === 'https:' && !url.username && !url.password;
  } catch { return false; }
}

function stories(rows) {
  if (!Array.isArray(rows)) return [];
  const seen = new Set();
  return rows.filter(x => {
    if (!x || typeof x.title !== 'string' || !x.title.trim() || typeof x.source !== 'string' ||
        !Array.isArray(x.tags) || !Number.isFinite(new Date(x.date * 1000).getTime()) ||
        typeof x.url !== 'string' || !/^https:\/\/[^/\s]/i.test(x.url) || !isWebAddress(x.url) || seen.has(x.url)) return false;
    seen.add(x.url);
    return true;
  }).sort((a, b) => b.date - a.date);
}

function bookmarks() {
  try {
    const lookup = new Map(feed.map(x => [x.url, x]));
    const archived = stories(JSON.parse(read('radarSaved') || '[]'));
    return archived.map(x => lookup.get(x.url) || x);
  } catch { return []; }
}

let feed = typeof news === 'undefined' ? [] : stories(news.items);
let edition = typeof news === 'undefined' ? {} : news;
let updated = feed.length ? news.updated : 0;
let saved = bookmarks();
let openStory = null;
let inSaved = false;
let topic = '';
let source = '';
let keyword = '';
let visible = pageSize;
let results = [];
let selected = 0;
let highlights = [];
let timer;
// This filter refers to the original source only. All new stories are in Vietnamese.
function preferredLanguage() {
  const lang = read('radarOrigin');
  return ['vi', 'en'].includes(lang) ? lang : '';
}
$('lang').value = preferredLanguage();

function updateStamp() {
  editionStatus();
  $('stamp').textContent = feed.length ? 'Tin mới nhất ' + formatTime(feed[0].date) : 'Chưa có dữ liệu';
}

function syncBookmarks() {
  saved = bookmarks();
  if (saved.length) write('radarSaved', JSON.stringify(saved));
}

async function refresh(quiet = false) {
  const button = $('refresh');
  if (button.disabled) return;
  if (location.protocol === 'file:') {
    location.reload();
    return;
  }
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  try {
    const url = new URL('news.js', document.baseURI);
    url.searchParams.set('v', Date.now());
    const response = await fetch(url, { cache: 'no-store', signal: controller.signal });
    if (!response.ok) throw new Error('Network');
    // Strict JSON only. Never evaluate downloaded code on refresh.
    const data = JSON.parse((await response.text()).replace(/^\s*const\s+news\s*=\s*/, ''));
    const latest = stories(data.items);
    if (!Number.isFinite(data.updated) || !latest.length ||
        latest.length !== data.items.length || !latest.every(hasSummary)) throw new Error('Data');
    if (data.updated < updated) throw new Error('Older');
    if (quiet && (updated === data.updated || document.querySelector('dialog[open]'))) return;
    const known = new Set(feed.map(x => x.url));
    const added = latest.filter(x => !known.has(x.url)).length;
    feed = latest;
    edition = data;
    updated = data.updated;
    recordVisit();
    syncBookmarks();
    updateStamp();
    renderTrends();
    render(false);
    if (!quiet || added) notify(added ? 'Đã cập nhật ' + added + ' bài mới' : 'Đã kiểm tra, chưa có bài mới');
  } catch {
    if (!quiet) notify('Chưa tải được tin mới. Vẫn giữ bản tin hiện tại.');
  } finally {
    clearTimeout(timeout);
    button.disabled = false;
    button.removeAttribute('aria-busy');
  }
}
$('refresh').onclick = () => refresh();

function notify(text) {
  if ($('reader').open) {
    $('readerStatus').textContent = text;
    $('readerStatus').hidden = false;
    clearTimeout(timer);
    timer = setTimeout(() => { $('readerStatus').hidden = true; }, 2500);
    return;
  }
  clearTimeout(timer);
  $('toast').textContent = text;
  $('toast').hidden = false;
  timer = setTimeout(() => { $('toast').hidden = true; }, 2200);
}

function paintTheme() {
  const dark = document.documentElement.dataset.theme === 'dark';
  $('theme').replaceChildren(icon(dark ? 'sun' : 'moon'));
  $('theme').setAttribute('aria-label', dark ? 'Chuyển sang chế độ sáng' : 'Chuyển sang chế độ tối');
}

$('theme').onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  write('radarTheme', root.dataset.theme);
  paintTheme();
};

// Preserve the original format so earlier saves (including expired RSS items) stay readable.
function paintSave(button, story) {
  const on = saved.some(x => x.url === story.url);
  const label = on ? 'Bỏ lưu' : 'Lưu bài';
  button.setAttribute('aria-pressed', on);
  button.setAttribute('aria-label', label + ' ' + story.title);
  button.title = label;
  button.replaceChildren(icon('bookmark'));
  if (button === $('saveLead') || button === $('saveStory')) button.append(node('span', '', on ? 'Đã lưu' : label));
  button.onclick = () => {
    const current = bookmarks();
    const next = on ? current.filter(x => x.url !== story.url) : stories([story, ...current]);
    if (!write('radarSaved', JSON.stringify(next))) {
      notify('Không lưu được. Hãy kiểm tra bộ nhớ trình duyệt.');
      return;
    }
    saved = next;
    notify(on ? 'Đã bỏ lưu bài viết' : 'Đã lưu bài viết');
    if (openStory) paintSave($('saveStory'), openStory);
    if (inSaved) {
      const index = [...document.querySelectorAll('article .save')].indexOf(button);
      render(false);
      const remaining = document.querySelectorAll('article .save');
      if (!openStory) (remaining[Math.min(index, remaining.length - 1)] || $('reset')).focus({preventScroll:true});
    } else {
      paintSavedCount();
      document.querySelectorAll('#list article .save').forEach((b, i) => paintSave(b, results[i]));
      if (highlights.length) paintSave($('saveLead'), highlights[selected]);
    }
  };
}

function paintSavedCount() {
  $('totalSaved').hidden = !saved.length;
  $('totalSaved').textContent = saved.length;
  $('saved').setAttribute('aria-label', 'Đã lưu, ' + saved.length + ' bài');
}

window.addEventListener('storage', event => {
  if (event.key === 'radarSaved' || event.key === null) {
    saved = bookmarks();
    render(false);
    if (openStory) paintSave($('saveStory'), openStory);
  }
});

const marks = new Map([
  ['VnExpress', ['Vn', '#a51344']], ['TechCrunch', ['TC', '#008747']],
  ['Tom’s Hardware', ['TH', '#c83127']], ['NVIDIA', ['N', '#537d00']],
  ['Vietnam.vn', ['VN','#ba283c']], ['GenK.vn', ['G', '#d8223b']],
  ['Kenh14', ['14','#da5a10']], ['Znews', ['Z','#047bad']],
  ['Dân trí', ['DT','#158254']], ['Tuổi Trẻ', ['TT','#d8223b']],
  ['Thanh Niên', ['TN','#0675bc']], ['GenK', ['G','#d8223b']]
]);
function avatar(name) {
  const colors = ['#2a609f','#7554a8','#067474','#465779','#a94868','#784d35'];
  const hash = [...name].reduce((acc, char) => acc + char.codePointAt(0), 0);
  const initials = publisher(name).replace(/^Báo /, '').split(/\s+/).slice(0, 2).map(s => s[0]).join('').toUpperCase();
  const [text, color] = marks.get(name) || [initials, colors[hash % colors.length]];
  const mark = node('span', 'avatar', text);
  mark.setAttribute('aria-hidden', 'true');
  mark.style.backgroundColor = color;
  return mark;
}

function hasSummary(item) {
  return item.vi === true && Array.isArray(item.summary) && item.summary.length >= 3 &&
    item.summary.every(s => typeof s === 'string' && s.trim());
}

function byline(item) {
  const meta = node('div', 'meta');
  meta.append(avatar(item.source), node('b', '', publisher(item.source)), timestamp(item.date));
  if (item.edited) meta.append(node('em','ai','Đã sửa'));
  for (const tag of item.tags) {
    meta.append(tag === 'Chip' ? node('em', 'chip', 'Bán dẫn') : node('em', 'ai', 'AI'));
  }
  return meta;
}

function openReader(item, queue = results, fromHistory = false) {
  prepareStory(item, queue, fromHistory);
  openStory = item;
  const available = hasSummary(item);
  const translated = item.originalLang === 'en' || (!item.originalLang && item.vi === false);
  $('readerTitle').textContent = item.title;
  $('readerMeta').replaceChildren(...byline(item).childNodes);
  const date = $('readerMeta').querySelector('time');
  date.textContent = formatTime(item.date);
  $('intro').textContent = available ? item.summary[0]
    : 'Bài này đã được lưu từ phiên bản cũ và chưa có bản tóm tắt. Bạn có thể đọc nội dung tại nguồn bên dưới.';
  $('details').hidden = !available;
  $('points').replaceChildren(...(available ? item.summary.slice(1).map(line => node('li', '', line)) : []));
  $('attribution').textContent = !available ? '' : translated
    ? 'Bản tóm tắt tiếng Việt từ nguồn tiếng Anh. Bản dịch tự động có thể sai, bạn có thể đối chiếu với bài gốc.'
    : 'Các ý chính được trích tự động từ ' + publisher(item.source) + '.';
  const canTranslate = translated && ['Hugging Face','Microsoft Research','Intel','Meta AI','TSMC','Mistral AI','arXiv','OpenAI', 'Anthropic', 'Google DeepMind', 'AMD', 'NVIDIA', 'TechCrunch', 'Tom’s Hardware', 'Semiconductor Engineering'].includes(item.source);
  $('translatedArticle').hidden = !canTranslate;
  if (canTranslate) {
    const translation = new URL('https://translate.google.com/translate');
    translation.search = new URLSearchParams({sl:'en', tl:'vi', u:item.url});
    $('translatedArticle').href = translation.href;
  } else {
    $('translatedArticle').removeAttribute('href');
    if (translated) $('attribution').textContent += ' Để xem toàn bài bằng tiếng Việt, hãy mở bài gốc và chọn Dịch trong trình duyệt.';
  }
  if (item.source === 'arXiv') $('attribution').textContent += ' Đây là bản thảo nghiên cứu, có thể chưa qua phản biện.';
  if (item.excerptTitle) $('attribution').textContent += ' Tiêu đề được trích từ bản dịch nội dung.';
  if (item.edited) $('attribution').textContent += ' Phát hiện thay đổi lúc '+formatTime(item.edited)+'.';
  readerTools(item);
  $('original').href = item.url;
  $('original').querySelector('span').textContent = 'Đọc toàn bài' + (translated ? ' (tiếng Anh)' : '');
  $('original').title = 'Mở bài gốc tại ' + publisher(item.source);
  paintSave($('saveStory'), item);
  if (!$('reader').open) $('reader').showModal();
  else $('readerBody').focus({preventScroll:true});
  $('readerBody').scrollTop = 0;
}

$('closeStory').onclick = () => $('reader').close();
$('reader').addEventListener('close', () => {
  endStory();
  openStory = null;
  if (document.activeElement === document.body) $('stream').focus({preventScroll:true});
});
$('reader').onclick = e => {
  if (e.target !== $('reader')) return;
  const r = $('reader').getBoundingClientRect();
  if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) $('reader').close();
};

function article(item) {
  const row = node('article');
  const content = node('div');
  const link = node('button', 'headline', item.title);
  link.setAttribute('aria-haspopup', 'dialog');
  link.onclick = () => openReader(item);
  const save = node('button', 'save');
  paintSave(save, item);
  content.append(byline(item), link);
  decorateRow(row, content, item);
  row.append(content, save);
  return row;
}

function heat(x) {
  if (Number.isFinite(x.heat) && !inSaved) return x.heat;
  return Math.pow(2, -Math.max(0, updated - x.date) / (32 * 3600));
}

function byHeat(a, b) {
  return heat(b) - heat(a) || b.date - a.date || a.url.localeCompare(b.url);
}

const positions = [[123, -84], [-139, -42], [56, 86], [-94, 99], [165, 44]];
function setupFeature() {
  const display = !inSaved && !topic && !source && !keyword && !$('query').value.trim()
    && !insightFilter && $('sort').value!=='personal' && !sinceVisit && !$('company').value && !onlyToday && !onlyUnread && !following && results.length > 0;
  $('spotlight').hidden = !display;
  if (!display) return;
  highlights = dailyHighlights(results);
  $('pages').replaceChildren();
  const scope = document.querySelector('.scope');
  scope.querySelectorAll('.target').forEach(el => el.remove());
  highlights.forEach((story, i) => {
    const button = node('button');
    button.setAttribute('aria-label', 'Tin ' + (i + 1) + ' — ' + story.title);
    button.onclick = () => showSlide(i);
    $('pages').append(button);
    const [x, y] = positions[i];
    const target = node('button', 'target');
    target.tabIndex = -1;
    target.title = story.title;
    target.setAttribute('aria-label', story.title);
    target.style.left = (360 + x) + 'px';
    target.style.top = (250 + y) + 'px';
    target.onclick = button.onclick;
    scope.append(target);
  });
  for (const el of document.querySelectorAll('#controls > :not(#openBrief)')) el.hidden = highlights.length < 2;
  showSlide(0);
}

function showSlide(index) {
  selected = (index + highlights.length) % highlights.length;
  const story = highlights[selected];
  $('leadTags').textContent = story.tags.map(t => t === 'Chip' ? 'Bán dẫn' : 'AI').join(' · ');
  $('lead').replaceChildren(document.createTextNode(story.title), icon('arrow'));
  $('dek').textContent = story.summary?.[0] || '';
  $('lead').onclick = () => openReader(story, highlights);
  $('by').replaceChildren(avatar(story.source), node('b', '', publisher(story.source)), timestamp(story.date));
  paintSave($('saveLead'), story);
  const [x, y] = positions[selected];
  $('sweep').style.setProperty('--angle', Math.atan2(x, -y) + 'rad');
  document.querySelectorAll('.target').forEach((b, i) => b.classList.toggle('current', i === selected));
  [...$('pages').children].forEach((button, i) => button.setAttribute('aria-current', i === selected));
}

document.querySelector('.prev').onclick = () => showSlide(selected - 1);
document.querySelector('.next').onclick = () => showSlide(selected + 1);
let start;
$('spotlight').addEventListener('touchstart', e => {
  start = e.touches.length === 1 ? e.touches[0] : null;
}, {passive:true});
$('spotlight').addEventListener('touchend', e => {
  if (!start || e.touches.length) return;
  const dx = e.changedTouches[0].clientX - start.clientX;
  const dy = e.changedTouches[0].clientY - start.clientY;
  if (Math.abs(dx) > 55 && Math.abs(dx) > Math.abs(dy) * 2) showSlide(selected + (dx < 0 ? 1 : -1));
  start = null;
});

// Each sparkline shows the number of headlines per Vietnam calendar day.
const terms = ['OpenAI','ChatGPT','NVIDIA','Claude','Intel','AMD','TSMC','DeepSeek','Google','Gemini',
  'AI','Apple','Microsoft','GPU','CPU','Anthropic','Samsung','Vi mạch','Chip','Bán dẫn','Qualcomm','ASML','Ryzen'];
const termPatterns = new Map(terms.map(word => [
  word, new RegExp('(?:^|[^\\p{L}\\p{N}])' + word + '(?![\\p{L}\\p{N}])', word === 'AI' ? 'u' : 'iu')
]));
function mentions(title, word) {
  return termPatterns.get(word).test(title);
}
function spark(values) {
  const coords = values.map((v,i) => [1 + i * 12, 24 - 21 * v / Math.max(...values)]);
  const plot = document.createElementNS('http://www.w3.org/2000/svg','svg');
  plot.setAttribute('viewBox','0 0 75 27');
  plot.setAttribute('aria-hidden','true');
  const points = coords.map(pair => pair.join(',')).join(' ');
  const fill = document.createElementNS(plot.namespaceURI,'polygon');
  fill.setAttribute('points', '1,26 ' + points + ' 73,26');
  fill.setAttribute('fill', 'currentColor');
  fill.setAttribute('opacity', '.09');
  const line = document.createElementNS(plot.namespaceURI,'polyline');
  line.setAttribute('points', points);
  line.setAttribute('stroke','currentColor');
  plot.append(fill, line);
  return plot;
}

function renderTrends() {
  $('trends').replaceChildren();
  const stats = terms.map(word => {
    const values = Array(7).fill(0);
    for (const x of feed) {
      const age = currentDay() - localDay(x.date);
      if (age >= 0 && age < 7 && mentions(x.title, word)) values[6 - age]++;
    }
    return {word, values, count: values.reduce((a,b) => a+b,0)};
  }).filter(x => x.count).sort((a,b) => b.count - a.count).slice(0,5);
  $('trendBox').hidden = !stats.length;
  stats.forEach(({word, values, count}, i) => {
    const b = node('button','trend');
    b.append(node('span','',String(i + 1).padStart(2,'0')),node('strong','', word),spark(values),node('b','',count));
    b.setAttribute('aria-label', word + ', ' + count + ' bài trong 7 ngày');
    b.title = 'Số bài theo ngày từ cũ đến mới: ' + values.join(' · ');
    b.onclick = () => {
      const remove = keyword === word;
      resetFilters(false);
      keyword = remove ? '' : word;
      if (remove) $('lang').value = preferredLanguage();
      jump();
    };
    $('trends').append(b);
  });
}

function sourceButton([name, count]) {
  const b = node('button','source');
  b.append(avatar(name), node('span','',publisher(name)), node('b','',count));
  b.title = name;
  b.setAttribute('aria-pressed', source === name);
  b.onclick = () => {
    if ($('directory').open) $('directory').close();
    source = source === name ? '' : name;
    jump();
  };
  return b;
}

function sourceOptions() {
  const counts = new Map();
  for (const item of inSaved ? saved : feed) {
    counts.set(item.source, (counts.get(item.source) || 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0],'vi'));
}

function renderDirectory() {
  const q = normalize($('sourceQuery').value.trim());
  const matches = sourceOptions().filter(([name]) => normalize(name).includes(q));
  $('directoryList').replaceChildren(...matches.map(sourceButton));
  if (!matches.length) $('directoryList').textContent = 'Không tìm thấy nguồn tin.';
  $('directoryList').scrollTop = 0;
}

$('chooseSource').onclick = $('allSources').onclick = () => {
  $('sourceQuery').value = '';
  renderDirectory();
  $('directory').showModal();
};
$('sourceQuery').oninput = renderDirectory;
$('close').onclick = () => $('directory').close();
$('directory').onclick = e => {
  const rect = $('directory').getBoundingClientRect();
  if (e.clientX < rect.left || e.clientX > rect.right || e.clientY < rect.top || e.clientY > rect.bottom) {
    $('directory').close();
  }
};

function activeFilter(label, remove) {
  const b = node('button', '', label);
  b.append(icon('close'));
  b.setAttribute('aria-label', 'Bỏ lọc ' + label);
  b.onclick = () => { remove(); render(); };
  $('active').append(b);
}

function render(resetLimit = true) {
  if (resetLimit) visible = pageSize;
  const q = normalize($('query').value.trim());
  const lang = $('lang').value;
  const sort = $('sort').value;
  const catalog = insightFilter?.stats ? stories([...feed,...saved]) : inSaved ? saved : feed;
  const matching = catalog.filter(x => {
    const age = currentDay() - localDay(x.date);
    return (!lang || lang === (x.originalLang || (x.vi ? 'vi' : 'en'))) && (!topic || x.tags.includes(topic))
      && (!source || x.source === source) && (!keyword || (age >= 0 && age < 7 && mentions(x.title, keyword)))
      && (!q || searchable(x).includes(q)) && quickMatch(x);
  });
  results = matching;
  if (sort === 'personal') results = recommend(results);
  if (sort === 'old') results.reverse();
  if (sort === 'hot') results.sort(byHeat);
  if (['hot','personal'].includes(sort) && !insightFilter && !inSaved && !source && !q && !keyword && !following) results = distinctEvents(results);
  $('hotNote').textContent = sort==='personal' ? 'Ưu tiên chủ đề đã đọc, từ khóa theo dõi và bài chưa đọc' : 'Xếp theo độ mới và số nguồn';
  $('hotNote').hidden = !['hot','personal'].includes(sort) || !results.length || inSaved;
  paintQuickFilters();
  $('refresh').hidden = inSaved;
  $('archive').hidden = !inSaved;
  $('backup').disabled = !saved.length;
  $('query').setAttribute('aria-label', 'Tìm trong tiêu đề, nội dung và nguồn tin');
  $('refresh').classList.toggle('right', !!q);
  $('heading').textContent = inSaved ? 'Bài đã lưu' : q ? 'Kết quả tìm kiếm' : 'Dòng tin';
  $('count').textContent = results.length + (results.length < matching.length ? ' tin' : ' bài');
  $('stamp').hidden = inSaved || !!q;
  $('home').setAttribute('aria-pressed', !inSaved);
  $('saved').setAttribute('aria-pressed', inSaved);
  paintSavedCount();
  for (const b of $('topics').children) b.setAttribute('aria-pressed', b.dataset.topic === topic);
  $('language').textContent = lang ? $('lang').selectedOptions[0].text : 'Nguồn gốc';
  $('order').textContent = sort==='personal' ? 'Gợi ý' : $('sort').selectedOptions[0].text;
  $('lang').parentNode.classList.toggle('changed', !!lang);
  $('sort').parentNode.classList.toggle('changed', sort !== 'hot');
  $('sort').parentNode.querySelector('use').setAttribute('href', sort === 'hot' ? '#i-hot' : '#i-sort');
  $('active').replaceChildren();
  if (insightFilter) activeFilter(insightFilter.key+(insightFilter.stats?' · Đã đọc':' · 24 giờ'),()=>insightFilter=null);
  if (following) activeFilter('Theo dõi: ' + watched.join(', '), () => following = false);
  if (source) activeFilter(source, () => source = '');
  if (keyword) activeFilter(keyword + ' · 7 ngày', () => {
    keyword = '';
    $('lang').value = preferredLanguage();
  });
  if (lang) activeFilter($('language').textContent, () => changeLanguage(''));
  if (sort !== 'hot') activeFilter($('order').textContent, () => $('sort').value = 'hot');
  $('active').hidden = !$('active').children.length;
  setupFeature();

  $('list').replaceChildren();
  appendPage();
  const emptySaved = inSaved && !saved.length;
  const missing = !inSaved && !feed.length;
  $('empty').hidden = results.length > 0;
  if (!results.length) {
    $('empty').querySelector('use').setAttribute('href', emptySaved ? '#i-bookmark' : '#i-search');
    $('empty').querySelector('h3').textContent = emptySaved ? 'Chưa có bài đã lưu' : missing ? 'Không thể tải bản tin' : 'Không có bài phù hợp';
    $('empty').querySelector('p').textContent = emptySaved ? 'Nhấn biểu tượng lưu cạnh tiêu đề để đọc lại sau.'
      : missing ? 'Thử tải lại trang hoặc mở mục Đã lưu.' : 'Thử từ khóa khác hoặc xóa bộ lọc.';
    if (onlyToday && !inSaved && !feed.some(x => localDay(x.date) === currentDay())) {
      $('empty').querySelector('h3').textContent = 'Chưa có tin mới hôm nay';
      $('empty').querySelector('p').textContent = 'Bản tin tính từ 0 giờ Việt Nam. Bạn có thể xem các tin gần nhất trong lúc chờ cập nhật.';
    }
    $('reset').textContent = emptySaved ? 'Xem bản tin' : missing ? 'Tải lại' : 'Xóa bộ lọc';
    $('reset').onclick = () => {
      if (missing) return location.reload();
      if (emptySaved) return navigate(false);
      resetFilters();
      jump();
    };
  }
  const entries = sourceOptions();
  $('sourceBox').hidden = !entries.length;
  $('chooseSource').disabled = !entries.length;
  $('sources').replaceChildren(...entries.slice(0, 5).map(sourceButton));
  $('sourceCount').textContent = entries.length;
  $('allSources').hidden = entries.length <= 5;
  $('trendBox').hidden = inSaved || !$('trends').children.length;
  for (const b of $('trends').children) b.setAttribute('aria-pressed', b.querySelector('strong').textContent === keyword);
}

function appendPage() {
  const start = $('list').childElementCount;
  $('list').append(...results.slice(start, visible).map(article));
  $('more').hidden = visible >= results.length;
}

$('more').onclick = e => {
  const first = visible;
  visible += pageSize;
  appendPage();
  if (e.detail === 0) $('list').children[first].querySelector('.headline').focus();
};

function changeLanguage(value) {
  $('lang').value = value;
  if (!inSaved) write('radarOrigin', value);
}
function resetFilters(persist = true) {
  insightFilter = null;
  $('company').value = '';
  sinceVisit = onlyToday = onlyUnread = following = false;
  topic = source = keyword = $('query').value = '';
  if (persist) changeLanguage('');
  else $('lang').value = '';
  $('sort').value = 'hot';
}
function jump() {
  render();
  window.scrollTo(0,0);
}
function navigate(bookmarksMode) {
  inSaved = bookmarksMode;
  $('lang').value = bookmarksMode ? '' : preferredLanguage();
  insightFilter = null;
  $('company').value = '';
  sinceVisit = onlyToday = onlyUnread = following = false;
  topic = source = keyword = $('query').value = '';
  $('sort').value = 'hot';
  $('openSearch').setAttribute('aria-expanded', 'false');
  jump();
}

$('home').onclick = () => navigate(false);
$('saved').onclick = () => navigate(!inSaved);
document.querySelector('.brand').onclick = e => {
  if (e.ctrlKey || e.metaKey || e.shiftKey || e.altKey) return;
  e.preventDefault();
  navigate(false);
};
for (const b of $('topics').children) {
  b.onclick = () => { topic = b.dataset.topic; jump(); };
}
$('lang').onchange = () => { changeLanguage($('lang').value); render(); };
$('sort').onchange = () => render();
$('query').oninput = jump;
function toggleSearch(open) {
  $('openSearch').setAttribute('aria-expanded', open);
  if (open) $('query').focus();
  else {
    $('query').value = '';
    jump();
    if ($('openSearch').offsetWidth) $('openSearch').focus();
    else $('query').blur();
  }
}
$('openSearch').onclick = () => toggleSearch($('openSearch').getAttribute('aria-expanded') !== 'true');
$('clear').onclick = () => toggleSearch(false);
document.addEventListener('keydown', e => {
  if (document.querySelector('dialog[open]') || e.isComposing) return;
  if (e.key === 'Escape' && ($('query').value || $('openSearch').getAttribute('aria-expanded') === 'true')) {
    e.preventDefault();
    toggleSearch(false);
  }
  if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.matches('input,select')) {
    e.preventDefault();
    toggleSearch(true);
  }
});
