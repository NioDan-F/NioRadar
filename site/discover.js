'use strict';
const exploreNames = {week:'Tổng kết tuần', tools:'Công cụ AI miễn phí', models:'Mô hình mới', repos:'GitHub Trending · AI'};
const taskLabels = {'text-generation':'Sinh văn bản','image-text-to-text':'Hiểu ảnh và văn bản','text-to-image':'Tạo ảnh',
  'automatic-speech-recognition':'Nhận dạng giọng nói','text-to-speech':'Tổng hợp giọng nói','text-to-video':'Tạo video',
  'feature-extraction':'Trích xuất đặc trưng','image-to-video':'Ảnh thành video','text-classification':'Phân loại văn bản'};

function renderDiscover(section) {
  const dialog = $('discover');
  const panel = $('discoverItems');
  const catalog = edition.catalog || {};
  const block = catalog[section] || {};
  const isWeekly = section==='repos' && block.kind==='weekly';
  $('discoverTitle').textContent = isWeekly ? 'Dự án AI mới trong tuần' : exploreNames[section];
  panel.replaceChildren();
  const caption = text => panel.append(node('p','caption',text));
  if (section==='week') {
    const data = edition.week;
    if (!data || !data.ids.length) caption('Chưa có đủ dữ liệu trong 7 ngày qua.');
    else {
      caption(calendar.format(data.start*1000)+' – '+calendar.format(updated*1000)+' · 7 ngày gần nhất theo giờ Việt Nam');
      const metrics = node('div','weekStats');
      for (const [key,label] of [['events','Sự kiện'],['ai','AI'],['chip','Bán dẫn']]) {
        const box = node('div');
        box.append(node('strong','',data[key]),node('span','',label));
        metrics.append(box);
      }
      panel.append(metrics);
      caption(data.articles+' bài · Một sự kiện có thể thuộc cả hai chủ đề. Ưu tiên sự kiện được nhiều nguồn đưa tin.');
      const stories = data.ids.map(id=>feed.find(x=>x.id===id)).filter(Boolean);
      for (const item of stories) {
        const b = node('button','discoverRow');
        b.append(node('small','',formatTime(item.date)+' · '+item.source),node('strong','',item.title),
          node('span','',item.summary[0]));
        b.onclick = ()=>openReader(item,stories);
        panel.append(b);
      }
    }
  } else {
    if (section==='tools') caption('Phần mềm mã nguồn mở chạy trên máy cá nhân. Kiểm tra cấu hình và giấy phép của mô hình trước khi tải.');
    if (section==='models') caption('Mô hình công khai mới đăng trên Hugging Face trong 30 ngày qua. Điều kiện sử dụng tùy từng mô hình.');
    if (section==='repos') caption(isWeekly ? 'GitHub Trending tạm thiếu dữ liệu. Đây là các dự án AI tạo trong 7 ngày qua, xếp theo tổng số sao.' :
      'Lọc các dự án AI từ bảng GitHub Trending trong ngày. Mô tả do tác giả cung cấp.');
    if (block.updated) caption('Lấy dữ liệu lúc '+formatTime(block.updated));
    const list = section==='tools' ? catalog.tools : block.items;
    if (!list?.length) caption('Nguồn tạm thời chưa có dữ liệu. Hệ thống sẽ thử lại trong lần cập nhật tiếp theo.');
    for (const x of list||[]) {
      if (!/^[\w-][\w.-]*\/[\w-][\w.-]*$/.test(x.id)) continue;
      const a = node('a','discoverRow');
      a.href = (section==='models'?'https://huggingface.co/':'https://github.com/')+x.id;
      a.target = '_blank';
      a.rel = 'noopener noreferrer';
      const title = node('strong','',x.id+' ↗');
      if (section==='models') {
        a.append(node('small','',formatTime(x.date)+' · '+x.likes+' lượt thích'),title,
          node('span','',taskLabels[x.task] || x.task || 'Xem mô tả mô hình'));
      } else {
        const meta = section==='tools' ? x.license : isWeekly ? '★ '+x.stars+' sao' : x.today ? '★ '+x.today+' sao hôm nay' : 'GitHub Trending';
        a.append(node('small','',meta),title,node('span','',x.description));
      }
      panel.append(a);
    }
  }
  if (!dialog.open) dialog.showModal();
  panel.scrollTop = 0;
}
for (const button of $('explore').children) button.onclick = ()=>renderDiscover(button.dataset.section);
$('closeDiscover').onclick = ()=>$('discover').close();
