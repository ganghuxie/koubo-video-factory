// tts.mjs — 逐句合成口播（百度公开 TTS，无需 key）
// 用法: node tts.mjs <segments.json> <输出目录>
// segments.json: [{ "id": 1, "text": "第一句口播" }, ...]
// 输出: <输出目录>/seg01.mp3 ...
import fs from 'node:fs';
import path from 'node:path';

const [segFile, outDir] = process.argv.slice(2);
if (!segFile || !outDir) {
  console.error('用法: node tts.mjs <segments.json> <输出目录>');
  process.exit(1);
}
const segs = JSON.parse(fs.readFileSync(segFile, 'utf8'));
fs.mkdirSync(outDir, { recursive: true });

// 语速：5 偏慢，7 接近短视频口播节奏，9 偏快
const SPD = process.env.TTS_SPD ?? '7';
const sleep = (ms) => new Promise(r => setTimeout(r, ms));

async function synth(text, tries = 4) {
  let last = '';
  for (let k = 1; k <= tries; k++) {
    try {
      const url = `https://fanyi.baidu.com/gettts?lan=zh&text=${encodeURIComponent(text)}&spd=${SPD}&source=web`;
      const res = await fetch(url, {
        headers: { 'User-Agent': 'Mozilla/5.0', Referer: 'https://fanyi.baidu.com/' },
        signal: AbortSignal.timeout(20000),
      });
      const buf = Buffer.from(await res.arrayBuffer());
      const isMp3 = (buf[0] === 0xff && (buf[1] & 0xe0) === 0xe0) || buf.slice(0, 3).toString() === 'ID3';
      if (isMp3 && buf.length > 2000) return buf;
      last = `HTTP ${res.status} / ${buf.length}B`;
    } catch (e) {
      last = e.message;
    }
    await sleep(700 * k);
  }
  throw new Error(`重试 ${tries} 次仍失败: ${last}`);
}

const t0 = Date.now();
for (const seg of segs) {
  const buf = await synth(seg.text);
  const file = path.join(outDir, `seg${String(seg.id).padStart(2, '0')}.mp3`);
  fs.writeFileSync(file, buf);
  console.log(`seg${seg.id} ok ${(buf.length / 1024).toFixed(1)}KB`);
  await sleep(250);
}
console.log(`TTS 完成：${segs.length} 段，用时 ${((Date.now() - t0) / 1000).toFixed(1)}s`);
