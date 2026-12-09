// 从 Wikimedia Commons 搜索并下载「眼镜门店」相关图片素材 + 授权信息
import fs from 'node:fs';
import path from 'node:path';

const OUT = path.join(process.cwd(), '02_素材', '原图');
fs.mkdirSync(OUT, { recursive: true });

const UA = { 'User-Agent': 'EyewearVideoDemo/1.0 (personal research project)' };
const queries = [
  'eyeglasses retail store interior',
  'optical store glasses display',
  'eyeglasses frames shelf',
  'optician shop',
  'spectacles display case',
];

async function search(q, limit = 6) {
  const u = `https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search` +
    `&gsrsearch=${encodeURIComponent(q)}&gsrnamespace=6&gsrlimit=${limit}` +
    `&prop=imageinfo&iiprop=url|mime|size|extmetadata&iiurlwidth=2400`;
  const r = await fetch(u, { headers: UA });
  const j = await r.json();
  const pages = j.query?.pages ?? {};
  return Object.values(pages)
    .map(p => ({ title: p.title, info: p.imageinfo?.[0] }))
    .filter(x => x.info && /^image\/(jpeg|png|webp)$/.test(x.info.mime))
    .filter(x => Math.max(x.info.width, x.info.height) >= 1600);
}

const seen = new Set();
const picked = [];
for (const q of queries) {
  const rows = await search(q);
  for (const row of rows) {
    if (seen.has(row.title)) continue;
    seen.add(row.title);
    picked.push(row);
  }
}

const meta = [];
let i = 0;
for (const row of picked.slice(0, 8)) {
  i++;
  const url = row.info.thumburl || row.info.url;
  try {
    const res = await fetch(url, { headers: UA });
    if (!res.ok) throw new Error('HTTP ' + res.status);
    const buf = Buffer.from(await res.arrayBuffer());
    const ext = url.split('.').pop().split('?')[0];
    const file = `img${String(i).padStart(2, '0')}.${ext}`;
    fs.writeFileSync(path.join(OUT, file), buf);
    const em = row.info.extmetadata ?? {};
    meta.push({
      file,
      title: row.title,
      source: row.info.descriptionurl,
      license: em.LicenseShortName?.value ?? 'unknown',
      artist: (em.Artist?.value ?? '').replace(/<[^>]+>/g, '').trim(),
      width: row.info.width,
      height: row.info.height,
      bytes: buf.length,
    });
    console.log('OK', file, row.title, meta.at(-1).license);
  } catch (e) {
    console.log('FAIL', row.title, e.message);
  }
}
fs.writeFileSync(path.join(OUT, '..', '素材清单.json'), JSON.stringify({ query: queries, meta }, null, 2));
console.log('downloaded', meta.length);
