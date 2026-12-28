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

function stories(rows) {
  if (!Array.isArray(rows)) return [];
  const seen = new Set();
  return rows.filter(x => {
    if (!x || typeof x.title !== 'string' || !x.title.trim() || typeof x.source !== 'string' ||
        !Array.isArray(x.tags) || !Number.isFinite(new Date(x.date * 1000).getTime()) ||
        typeof x.url !== 'string' || !/^https:\/\/[^/\s]/i.test(x.url) || seen.has(x.url)) return false;
    seen.add(x.url);
    return true;
  }).sort((a, b) => b.date - a.date);
}

function bookmarks() {
  try { return stories(JSON.parse(read('radarSaved') || '[]')); } catch { return []; }
}

const feed = typeof news === 'undefined' ? [] : stories(news.items);
const updated = feed.length ? news.updated : 0;
let saved = bookmarks();
let inSaved = false;
let topic = '';
let source = '';
let keyword = '';
let visible = pageSize;
let results = [];
let selected = 0;
let highlights = [];
let timer;
function preferredLanguage() {
  const lang = read('radarLang');
  return ['vi', 'en'].includes(lang) ? lang : '';
}
$('lang').value = preferredLanguage();
$('stamp').textContent = updated ? 'Cập nhật ' + formatTime(updated) : 'Chưa có dữ liệu';

function notify(text) {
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
  if (button === $('saveLead')) button.append(node('span', '', on ? 'Đã lưu' : label));
  button.onclick = () => {
    const current = bookmarks();
    const next = on ? current.filter(x => x.url !== story.url) : stories([story, ...current]);
    if (!write('radarSaved', JSON.stringify(next))) {
      notify('Không lưu được. Hãy kiểm tra bộ nhớ trình duyệt.');
      return;
    }
    saved = next;
    notify(on ? 'Đã bỏ lưu bài viết' : 'Đã lưu bài viết');
    if (inSaved) {
      const index = [...document.querySelectorAll('article .save')].indexOf(button);
      render(false);
      const remaining = document.querySelectorAll('article .save');
      (remaining[Math.min(index, remaining.length - 1)] || $('reset')).focus({preventScroll:true});
    } else {
      paintSavedCount();
      document.querySelectorAll('article .save').forEach((b, i) => paintSave(b, results[i]));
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
  }
});

const marks = new Map([
  ['VnExpress', ['Vn', '#a51344']], ['TechCrunch', ['TC', '#008747']],
  ['Tom’s Hardware', ['TH', '#c83127']], ['NVIDIA', ['N', '#537d00']],
  ['Vietnam.vn', ['VN','#ba283c']], ['GenK.vn', ['G', '#d8223b']],
  ['Kenh14', ['14','#da5a10']], ['Znews', ['Z','#047bad']],
  ['Báo Dân trí', ['DT','#158254']], ['Báo Tuổi Trẻ', ['TT','#dd2233']]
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

function article(item) {
  const row = node('article');
  const content = node('div');
  const meta = node('div', 'meta');
  meta.append(avatar(item.source), node('b', '', publisher(item.source)), timestamp(item.date));
  for (const tag of item.tags) {
    meta.append(tag === 'Chip' ? node('em', 'chip', 'Bán dẫn') : node('em', 'ai', 'AI'));
  }
  if (!item.vi) meta.append(node('em', 'lang', 'EN'));
  const link = node('a', '', item.title);
  link.href = item.url;
  link.target = '_blank';
  link.rel = 'noopener noreferrer';
  link.lang = item.vi ? 'vi' : 'en';
  const save = node('button', 'save');
  paintSave(save, item);
  content.append(meta, link);
  row.append(content, save);
  return row;
}

// Prioritize recent Vietnamese headlines and vary the publishers in the carousel.
function featured(rows) {
  if (!rows.length) return [];
  const recent = rows.filter(x => x.date >= rows[0].date - 2 * day);
  const ranked = recent.slice().sort((a, b) => score(b) - score(a));
  function score(x) {
    const companies = x.title.match(/openai|nvidia|chatgpt|google|anthropic|amd|intel|tsmc|gemini|claude/gi) || [];
    return Number(x.vi) * 6 + Number(x.title.length >= 38 && x.title.length <= 100) * 3
      + Math.min(companies.length, 2) + Number(/bán dẫn|vi mạch|chip/i.test(x.title));
  }
  const chosen = [];
  for (const x of ranked) {
    if (!chosen.some(y => y.source === x.source)) chosen.push(x);
    if (chosen.length === 5) break;
  }
  return [...new Set([...chosen, ...ranked])].slice(0, 5);
}

const positions = [[123, -84], [-139, -42], [56, 86], [-94, 99], [165, 44]];
function setupFeature() {
  const display = !inSaved && !topic && !source && !keyword && !$('query').value.trim() && results.length > 1;
  $('spotlight').hidden = !display;
  if (!display) return;
  highlights = featured([...results].sort((a,b) => b.date - a.date));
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
  $('controls').hidden = highlights.length < 2;
  showSlide(0);
}

function showSlide(index) {
  selected = (index + highlights.length) % highlights.length;
  const story = highlights[selected];
  $('leadTags').textContent = story.tags.map(t => t === 'Chip' ? 'Bán dẫn' : 'Trí tuệ nhân tạo').join(' · ');
  $('lead').replaceChildren(document.createTextNode(story.title), icon('external'));
  $('lead').href = story.url;
  $('lead').lang = story.vi ? 'vi' : 'en';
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
  const stats = terms.map(word => {
    const values = Array(7).fill(0);
    for (const x of feed) {
      const age = localDay(updated) - localDay(x.date);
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
  const oldest = $('sort').value === 'old';
  results = (inSaved ? saved : feed).filter(x => {
    const age = localDay(updated) - localDay(x.date);
    return (!lang || lang === (x.vi ? 'vi' : 'en')) && (!topic || x.tags.includes(topic))
      && (!source || x.source === source) && (!keyword || (age >= 0 && age < 7 && mentions(x.title, keyword)))
      && (!q || normalize(x.title + ' ' + x.source).includes(q));
  });
  if (oldest) results.reverse();
  $('heading').textContent = inSaved ? 'Bài đã lưu' : q ? 'Kết quả tìm kiếm' : 'Dòng tin';
  $('count').textContent = results.length + ' bài';
  $('stamp').hidden = inSaved || !!q;
  $('home').setAttribute('aria-pressed', !inSaved);
  $('saved').setAttribute('aria-pressed', inSaved);
  paintSavedCount();
  for (const b of $('topics').children) b.setAttribute('aria-pressed', b.dataset.topic === topic);
  $('language').textContent = lang ? $('lang').selectedOptions[0].text : 'Ngôn ngữ';
  $('order').textContent = $('sort').selectedOptions[0].text;
  $('lang').parentNode.classList.toggle('changed', !!lang);
  $('sort').parentNode.classList.toggle('changed', oldest);
  $('active').replaceChildren();
  if (source) activeFilter(source, () => source = '');
  if (keyword) activeFilter(keyword + ' · 7 ngày', () => {
    keyword = '';
    $('lang').value = preferredLanguage();
  });
  if (lang) activeFilter($('language').textContent, () => changeLanguage(''));
  if (oldest) activeFilter('Cũ nhất', () => $('sort').value = 'new');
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
  if (e.detail === 0) $('list').children[first].querySelector('a').focus();
};

function changeLanguage(value) {
  $('lang').value = value;
  write('radarLang', value);
}
function resetFilters(persist = true) {
  topic = source = keyword = $('query').value = '';
  if (persist) changeLanguage('');
  else $('lang').value = '';
  $('sort').value = 'new';
}
function jump() {
  render();
  window.scrollTo(0,0);
}
function navigate(bookmarksMode) {
  inSaved = bookmarksMode;
  if (keyword) $('lang').value = preferredLanguage();
  topic = source = keyword = $('query').value = '';
  $('sort').value = 'new';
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
  if ($('directory').open || e.isComposing) return;
  if (e.key === 'Escape' && ($('query').value || $('openSearch').getAttribute('aria-expanded') === 'true')) {
    e.preventDefault();
    toggleSearch(false);
  }
  if (e.key === '/' && !e.ctrlKey && !e.metaKey && !e.altKey && !e.target.matches('input,select')) {
    e.preventDefault();
    toggleSearch(true);
  }
});

paintTheme();
drawRadar($('radar'));
renderTrends();
render();
