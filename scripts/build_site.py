#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse data/*.psv, validate, and build single-file index.html."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "5.7.0"
DATA = ROOT / "data"
CHAPTERS = json.loads((DATA / "chapters.json").read_text(encoding="utf-8"))
SRC = ROOT / "src" / "index.template.html"
OUT = ROOT / "index.html"
BUILD = ROOT / "build"
MANIFEST = ROOT / "manifest.webmanifest"
SW = ROOT / "sw.js"
SUBJECTS = [
    ("01-anatomy.psv", "anatomy", "解剖学", "人卫版《系统解剖学》第10版"),
    ("02-physiology.psv", "physiology", "生理学", "人卫版《生理学》第10版"),
    ("03-biochem.psv", "biochem", "生物化学", "人卫版《生物化学与分子生物学》第10版"),
    ("04-pathology.psv", "pathology", "病理学", "人卫版《病理学》第10版"),
    ("05-immunology.psv", "immunology", "免疫学", "人卫版《医学免疫学》第8版"),
    ("06-microbiology.psv", "microbiology", "微生物学", "人卫版《医学微生物学》第10版"),
    ("07-pharmacology.psv", "pharmacology", "药理学", "人卫版《药理学》第10版"),
    ("08-pathophysiology.psv", "pathophysiology", "病理生理学", "人卫版《病理生理学》第10版"),
]


def stripped_len(text):
    return len(re.sub(r"[\s，。；：、（）()/—\-]", "", text))


def write_pwa(version, build_hash):
    """Write manifest.webmanifest and sw.js alongside index.html."""
    manifest = {
        "name": "一阶段考试复习",
        "short_name": "一阶段复习",
        "description": "执业医师一阶段基础医学 8 科：554 个高频与常考考点、1189 道 A1/A2 配套练习，支持手机与电脑加密同步。",
        "lang": "zh-CN",
        "dir": "ltr",
        "id": "./",
        "start_url": "./",
        "scope": "./",
        "display": "standalone",
        "display_override": ["standalone", "minimal-ui"],
        "orientation": "any",
        "background_color": "#f3efe4",
        "theme_color": "#0f302c",
        "categories": ["education", "productivity"],
        "icons": [
            {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": "icons/icon-maskable-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable"},
            {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "shortcuts": [
            {"name": "开始刷题", "short_name": "刷题", "url": "./#quiz",
             "icons": [{"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"}]},
            {"name": "考点背诵", "short_name": "考点", "url": "./#points",
             "icons": [{"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"}]},
        ],
    }
    MANIFEST.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    sw_template = r'''/* 一阶段考试复习 Service Worker — 由 scripts/build_site.py 自动生成，请勿手改 */
const VERSION = '__VERSION__';
const BUILD_HASH = '__HASH__';
const CACHE_PREFIX = 'stage1-review-';
const CACHE_NAME = CACHE_PREFIX + VERSION + '-' + BUILD_HASH;
const PRECACHE = [
  './',
  './index.html',
  './manifest.webmanifest',
  './icons/icon-192.png',
  './icons/icon-512.png',
  './icons/icon-maskable-192.png',
  './icons/icon-maskable-512.png',
  './icons/apple-touch-icon.png'
];

self.addEventListener('install', event => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE_NAME);
    await cache.addAll(PRECACHE.map(path => new Request(new URL(path, self.registration.scope), { cache: 'reload' })));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', event => {
  event.waitUntil((async () => {
    const keys = await caches.keys();
    await Promise.all(keys
      .filter(key => key.startsWith(CACHE_PREFIX) && key !== CACHE_NAME)
      .map(key => caches.delete(key)));
    await self.clients.claim();
  })());
});

self.addEventListener('message', event => {
  if (event.data === 'SKIP_WAITING') self.skipWaiting();
});

self.addEventListener('fetch', event => {
  const req = event.request;
  if (req.method !== 'GET') return;

  let url;
  try { url = new URL(req.url); } catch (_) { return; }
  if (url.origin !== self.location.origin) return;
  if (url.pathname.includes('/sync/')) return;

  // 页面导航：联网优先，确保网页版与桌面版都能及时拿到新版本；断网时回退到缓存。
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      const cache = await caches.open(CACHE_NAME);
      try {
        const fresh = await fetch(req);
        if (fresh && fresh.ok) {
          cache.put('./index.html', fresh.clone()).catch(() => {});
          return fresh;
        }
        const cached = await cache.match('./index.html') || await cache.match('./');
        return cached || fresh;
      } catch (_) {
        const cached = await cache.match('./index.html') || await cache.match('./');
        return cached || new Response('离线状态下暂时无法打开，请联网后再试。', {
          status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' }
        });
      }
    })());
    return;
  }

  // 同源静态资源（图标、manifest）：缓存优先，缓存未命中再走网络。
  event.respondWith((async () => {
    const cache = await caches.open(CACHE_NAME);
    const cached = await cache.match(req);
    if (cached) return cached;
    try {
      const fresh = await fetch(req);
      if (fresh && fresh.ok) cache.put(req, fresh.clone()).catch(() => {});
      return fresh;
    } catch (_) {
      return new Response('', { status: 504, statusText: 'Offline' });
    }
  })());
});
'''
    SW.write_text(sw_template.replace("__VERSION__", version).replace("__HASH__", build_hash), encoding="utf-8")


ID_PREFIX = {
    "anatomy": "anat", "physiology": "phys", "biochem": "biochem", "pathology": "path",
    "immunology": "immun", "microbiology": "micro", "pharmacology": "pharm", "pathophysiology": "patho",
}


def clean_chapter(text):
    return re.sub(r"[\s\u3000\x00]+", "", text)


def build_chapter_map(key):
    """Stable chapter keys + official display labels + printed page ranges."""
    prefix = ID_PREFIX[key]
    ck = "biochemistry" if key == "biochem" else key
    chapters, by_label = [], {}
    for idx, ch in enumerate(CHAPTERS[ck]["chapters"], 1):
        label = f"{ch['num']} {ch['name']}"
        item = {"key": f"{prefix}-ch{idx:02d}", "label": label, "start": ch["start"], "end": ch["end"]}
        chapters.append(item)
        by_label[clean_chapter(label)] = item
    return chapters, by_label


def chapter_for_page(chapters, page):
    for ch in chapters:
        if ch["start"] <= page <= ch["end"]:
            return ch
    return None


def parse_source(source, chapters, label):
    m = re.match(r"^(人卫版《.+》第(?:10|8)版)·(.+)·p(\d+)$", source)
    if not m:
        raise ValueError(f"{label} 来源未标注教材版次/章节/印刷页：{source}")
    page = int(m.group(3))
    actual = chapter_for_page(chapters, page)
    if not actual:
        raise ValueError(f"{label} 来源页码 p{page} 不在教材任何章节范围内：{source}")
    if clean_chapter(m.group(2)) != clean_chapter(actual["label"]):
        raise ValueError(f"{label} 来源章节与页码不符：{source}（p{page} 属于 {actual['label']}）")
    return actual, page


def parse_section(lines, expected_fields, label):
    rows = []
    for lineno, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) != expected_fields:
            raise ValueError(f"{label} 第 {lineno} 行应有 {expected_fields} 列，实际 {len(parts)} 列：{line[:60]}")
        if any(not p for p in parts):
            raise ValueError(f"{label} 第 {lineno} 行存在空字段：{line[:60]}")
        rows.append(parts)
    return rows


def parse_subject(path, key, name, textbook):
    text = path.read_text(encoding="utf-8")
    sections = {"POINTS": [], "QUESTIONS": []}
    current = None
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("#SUBJECT|"):
            continue
        if s == "#POINTS":
            current = "POINTS"
            continue
        if s == "#QUESTIONS":
            current = "QUESTIONS"
            continue
        if current:
            if s and not s.startswith("id|chapter|"):
                sections[current].append(s)
    p_rows = parse_section(sections["POINTS"], 9, f"{path.name} POINTS")
    q_rows = parse_section(sections["QUESTIONS"], 13, f"{path.name} QUESTIONS")

    chapters, chapter_by_label = build_chapter_map(key)
    used_labels = set()
    points, questions, point_ids, question_ids = [], [], set(), set()
    cross_chapter = []
    prefix = ID_PREFIX[key]
    for row in p_rows:
        pid, chapter, title, level, front, back, keywords, mnemonic, source = row
        if not re.fullmatch(rf"{prefix}-\d{{2,3}}", pid):
            raise ValueError(f"考点编号格式错误：{pid}")
        if pid in point_ids:
            raise ValueError(f"考点编号重复：{pid}")
        point_ids.add(pid)
        level = int(level)
        if level not in (1, 2, 3):
            raise ValueError(f"考点 {pid} 重要度只能是 1/2/3")
        if clean_chapter(chapter) not in chapter_by_label:
            raise ValueError(f"考点 {pid} 章节不在规范章节表中：{chapter}")
        chap = chapter_by_label[clean_chapter(chapter)]
        src_chap, _ = parse_source(source, chapters, f"考点 {pid}")
        if chap["key"] != src_chap["key"]:
            raise ValueError(f"考点 {pid} 章节 {chap['label']} 与来源所在章节 {src_chap['label']} 不一致")
        used_labels.add(chap["label"])
        points.append({
            "id": pid, "subject": name, "subjectKey": key, "chapter": chap["label"], "chapterKey": chap["key"],
            "title": title, "level": level, "front": front, "back": back,
            "keywords": [k.strip() for k in re.split(r"[、,，;；]", keywords) if k.strip()],
            "mnemonic": "" if mnemonic == "-" else mnemonic,
            "source": source,
        })

    for row in q_rows:
        qid, chapter, qtype, stem, a, b, c, d, e, answer, explanation, point_id, source = row
        if not re.fullmatch(rf"{prefix}-q\d{{2,3}}", qid):
            raise ValueError(f"题目编号格式错误：{qid}")
        if qid in question_ids:
            raise ValueError(f"题目编号重复：{qid}")
        question_ids.add(qid)
        if qtype not in ("A1", "A2"):
            raise ValueError(f"题目 {qid} 题型只能是 A1/A2")
        if answer not in ("A", "B", "C", "D", "E"):
            raise ValueError(f"题目 {qid} 答案只能是 A-E")
        if point_id not in point_ids:
            raise ValueError(f"题目 {qid} 关联的考点不存在：{point_id}")
        if clean_chapter(chapter) not in chapter_by_label:
            raise ValueError(f"题目 {qid} 章节不在规范章节表中：{chapter}")
        chap = chapter_by_label[clean_chapter(chapter)]
        src_chap, _ = parse_source(source, chapters, f"题目 {qid}")
        if chap["key"] != src_chap["key"]:
            raise ValueError(f"题目 {qid} 章节 {chap['label']} 与来源所在章节 {src_chap['label']} 不一致")
        used_labels.add(chap["label"])
        questions.append({
            "id": qid, "subject": name, "subjectKey": key, "chapter": chap["label"], "chapterKey": chap["key"],
            "type": qtype, "stem": stem, "options": [a, b, c, d, e],
            "answer": "ABCDE".index(answer), "explanation": explanation,
            "pointId": point_id, "source": source,
        })

    pmap = {p["id"]: p for p in points}
    for q in questions:
        if q["chapterKey"] != pmap[q["pointId"]]["chapterKey"]:
            cross_chapter.append(q["id"])

    return {
        "key": key, "name": name, "textbook": textbook, "file": path.name,
        "chapters": [{"key": c["key"], "label": c["label"]} for c in chapters if c["label"] in used_labels],
        "points": points, "questions": questions,
        "crossChapterQuestions": cross_chapter,
    }


def main():
    subjects = []
    all_p, all_q = [], []
    for filename, key, name, textbook in SUBJECTS:
        path = DATA / filename
        if not path.exists():
            raise FileNotFoundError(f"缺少数据文件：{path}")
        subj = parse_subject(path, key, name, textbook)
        if not 50 <= len(subj["points"]) <= 125:
            raise ValueError(f"{name} 高频考点数应在 50～125 之间，实际 {len(subj['points'])}")
        counts = {}
        pmap = {p["id"]: p for p in subj["points"]}
        for q in subj["questions"]:
            counts[q["pointId"]] = counts.get(q["pointId"], 0) + 1
        missing = [p["id"] for p in subj["points"] if counts.get(p["id"], 0) < 2]
        if missing:
            raise ValueError(f"{name} 以下考点配套题不足 2 道：{', '.join(missing[:8])}{' 等' if len(missing) > 8 else ''}")
        a2_count = sum(1 for q in subj["questions"] if q["type"] == "A2")
        if a2_count < 14:
            raise ValueError(f"{name} A2 病例题偏少，应至少 14 题，实际 {a2_count}")
        for p in subj["points"]:
            if not re.match(r"^人卫版《.+》第(?:10|8)版·.+·p\d+$", p["source"]):
                raise ValueError(f"考点 {p['id']} 来源未标注教材版次/章节/印刷页：{p['source']}")
        for q in subj["questions"]:
            if not re.match(r"^人卫版《.+》第(?:10|8)版·.+·p\d+$", q["source"]):
                raise ValueError(f"题目 {q['id']} 来源未标注教材版次/章节/印刷页：{q['source']}")
            try:
                len(set(q["options"])) == 5
            except Exception:
                raise ValueError(f"题目 {q['id']} 选项异常")
            if len({re.sub(r'\s+', '', o) for o in q["options"]}) != 5:
                raise ValueError(f"题目 {q['id']} 存在重复选项")
        subjects.append(subj)
        all_p.extend(subj["points"])
        all_q.extend(subj["questions"])

    # 题干全局去重（忽略标点与空白）
    seen_stems = {}
    for q in all_q:
        norm = re.sub(r"[，。？、；：\s（）()\"'“”‘’]", "", q["stem"])
        if norm in seen_stems:
            raise ValueError(f"题目题干重复：{seen_stems[norm]} 与 {q['id']}：{q['stem']}")
        seen_stems[norm] = q["id"]

    # 防止“正确项明显最长”的应试线索：统计并阻断 ≥6 字的差距
    cue6 = []
    for q in all_q:
        ans_len = stripped_len(q["options"][q["answer"]])
        other_max = max(stripped_len(o) for i, o in enumerate(q["options"]) if i != q["answer"])
        if ans_len - other_max >= 6:
            cue6.append((q["id"], ans_len - other_max))
    if cue6:
        raise ValueError("以下题目正确项仍明显长于干扰项（≥6字）：" + ", ".join(f"{i}+{m}" for i, m in cue6[:8]))

    a2_total = sum(1 for q in all_q if q["type"] == "A2")
    if len(all_p) < 450:
        raise ValueError(f"考点总数异常偏少：{len(all_p)}")
    if a2_total < 120:
        raise ValueError(f"A2 病例题总数偏少：{a2_total}")
    mnemonic_count = sum(1 for p in all_p if p["mnemonic"])
    if mnemonic_count < 140:
        raise ValueError(f"口诀数量偏少：{mnemonic_count}")
    cross_chapter_total = sum(len(s["crossChapterQuestions"]) for s in subjects)

    content = {
        "meta": {
            "title": "一阶段考试复习",
            "subtitle": "基础医学 · 8 科 · 教材逐条核对",
            "version": VERSION,
            "pointCount": len(all_p),
            "questionCount": len(all_q),
            "a2Count": a2_total,
            "mnemonicCount": mnemonic_count,
            "textbookEditions": [
                "《系统解剖学》第10版", "《生理学》第10版", "《生物化学与分子生物学》第10版",
                "《病理学》第10版", "《医学免疫学》第8版", "《医学微生物学》第10版",
                "《药理学》第10版", "《病理生理学》第10版",
            ],
            "disclaimer": "内容以人卫版 8 本教材（《系统解剖学》《生理学》《生物化学与分子生物学》《病理学》《药理学》《病理生理学》《医学微生物学》第10版，《医学免疫学》第8版）为依据，逐条对照教材正文核对并标注章节与印刷页码；考点按教材章节体系精选高频与常考内容，不是官方考试大纲的穷尽清单；题目为原创 A1/A2 练习，不是官方真题，也不照搬培训机构题库；仅供复习参考，临床决策请以最新指南和教材为准。",
        },
        "subjects": [{
            "key": s["key"], "name": s["name"], "textbook": s["textbook"],
            "chapters": s["chapters"],
            "pointCount": len(s["points"]), "questionCount": len(s["questions"]),
        } for s in subjects],
        "points": all_p,
        "questions": all_q,
    }
    BUILD.mkdir(exist_ok=True)
    (BUILD / "content.json").write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    distinct_long = sum(1 for q in all_q if stripped_len(q["options"][q["answer"]]) > max(
        stripped_len(o) for i, o in enumerate(q["options"]) if i != q["answer"]))
    (BUILD / "vocab_report.json").write_text(json.dumps({
        "version": VERSION,
        "subjects": [{"name": s["name"], "points": len(s["points"]), "questions": len(s["questions"]),
                      "a1": sum(1 for q in s["questions"] if q["type"] == "A1"),
                      "a2": sum(1 for q in s["questions"] if q["type"] == "A2"),
                      "mnemonics": sum(1 for p in s["points"] if p["mnemonic"]),
                      "textbook": s["textbook"]} for s in subjects],
        "totalPoints": len(all_p), "totalQuestions": len(all_q), "a1": len(all_q) - a2_total, "a2": a2_total,
        "a2Share": round(a2_total / len(all_q) * 100, 1),
        "mnemonics": mnemonic_count,
        "optionCueUniqueLong": distinct_long,
        "optionCueGap6": 0,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (BUILD / "verification_report.json").write_text(json.dumps({
        "version": VERSION,
        "checks": ["考点数 50–125/科", "每考点≥2题", "A2≥14/科", "题干全局去重", "选项无重复",
                   "考点章节与来源章节一致", "题目章节与来源章节一致", "来源章节与教材页码范围一致",
                   "来源含版次/章节/印刷页", "正确项最长线索差距≥6字=0", "口诀≥140条"],
        "points": len(all_p), "questions": len(all_q), "a1": len(all_q) - a2_total, "a2": a2_total,
        "a2Share": round(a2_total / len(all_q) * 100, 1), "mnemonics": mnemonic_count,
        "optionCueUniqueLong": distinct_long, "optionCueGap6": 0,
        "sourcePages": len(all_p) + len(all_q),
        "metadata": {
            "chapterKeySource": "data/chapters.json（按人卫教材目录逐章页码范围校验）",
            "chapterLabelMismatch": 0, "pointChapterMismatch": 0, "questionChapterMismatch": 0,
            "crossChapterQuestions": cross_chapter_total,
            "auditReport": "build/metadata_audit.json",
        },
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    template = SRC.read_text(encoding="utf-8")
    if "/*__CONTENT__*/" not in template:
        raise ValueError("模板缺少 /*__CONTENT__*/ 占位符")
    payload = "window.__STAGE1_DB__ = " + json.dumps(content, ensure_ascii=False, separators=(",", ":")) + ";"
    html = template.replace("/*__CONTENT__*/", payload)
    OUT.write_text(html, encoding="utf-8")
    build_hash = hashlib.sha256(html.encode("utf-8")).hexdigest()[:8]
    write_pwa(VERSION, build_hash)
    print(f"BUILT {OUT} bytes={OUT.stat().st_size} subjects={len(subjects)} points={len(all_p)} questions={len(all_q)} version={VERSION} pwa={build_hash}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BUILD ERROR:", exc, file=sys.stderr)
        sys.exit(1)