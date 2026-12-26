#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parse data/*.psv, validate, and build single-file index.html."""
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = "6.7.0"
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

# v6.7.0 整卷模考蓝图：完全对齐 2026 年河北医科大学 2024 级临床医学类第一阶段考试原卷。
# 原卷结构为 A1 150 / A2 20 / B1 30，120 分钟，每题 0.5 分，总分 100；分科题量按原卷实际统计。
EXAM_BLUEPRINT = {
    "anatomy": {"a1": 16, "a2": 2, "b1": 3, "total": 21},
    "physiology": {"a1": 19, "a2": 3, "b1": 4, "total": 26},
    "biochem": {"a1": 13, "a2": 2, "b1": 3, "total": 18},
    "immunology": {"a1": 18, "a2": 1, "b1": 4, "total": 23},
    "microbiology": {"a1": 16, "a2": 3, "b1": 3, "total": 22},
    "pathology": {"a1": 20, "a2": 3, "b1": 4, "total": 27},
    "pathophysiology": {"a1": 18, "a2": 2, "b1": 3, "total": 23},
    "pharmacology": {"a1": 30, "a2": 4, "b1": 6, "total": 40},
}


def stripped_len(text):
    return len(re.sub(r"[\s，。；：、（）()/—\-]", "", text))


def write_pwa(version, build_hash, point_count=0, question_count=0, b1_count=0):
    """Write manifest.webmanifest and sw.js alongside index.html."""
    manifest = {
        "name": "一阶段考试复习",
        "short_name": "一阶段复习",
        "description": f"执业医师一阶段基础医学 8 科：{point_count} 个高频与常考考点、{question_count} 道 A1/A2/B1 配套练习（含 {b1_count} 道 B1 共用选项题）、200 题整卷模考、题目评论区与双端同步。",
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
            {"name": "整卷模考", "short_name": "模考", "url": "./#quiz-mock",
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
const NAV_REVALIDATE_GAP_MS = 5 * 60 * 1000;
const NAV_STAMP_KEY = new URL('./__sw_navigation_stamp__', self.registration.scope).href;
const PRECACHE = [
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
    await cache.put(NAV_STAMP_KEY, new Response(String(Date.now())));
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

  // 页面导航：缓存优先（stale-while-revalidate），先立即返回本地缓存，再在后台限频更新；
  // 没有缓存时才等待网络。这样弱网/断网下打开页面不用等 GitHub Pages 响应。
  if (req.mode === 'navigate') {
    const cachePromise = caches.open(CACHE_NAME);
    const cachedPromise = cachePromise.then(cache =>
      cache.match('./index.html').then(hit => hit || cache.match('./'))
    );
    const updatePromise = (async () => {
      const cache = await cachePromise;
      const cached = await cachedPromise;
      if (cached) {
        const stampResp = await cache.match(NAV_STAMP_KEY);
        const stamp = stampResp ? Number(await stampResp.text()) || 0 : 0;
        if (Date.now() - stamp < NAV_REVALIDATE_GAP_MS) return null;
      }
      try {
        const fresh = await fetch(req, { cache: 'no-store' });
        if (fresh && fresh.ok) {
          await cache.put('./index.html', fresh.clone());
          await cache.put(NAV_STAMP_KEY, new Response(String(Date.now())));
        }
        return fresh;
      } catch (_) {
        return null;
      }
    })();
    event.waitUntil(updatePromise.then(() => {}).catch(() => {}));
    event.respondWith((async () => {
      const cached = await cachedPromise;
      if (cached) return cached;
      const fresh = await updatePromise;
      if (fresh && fresh.ok) return fresh;
      return new Response('离线状态下暂时无法打开，请联网后再试。', {
        status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' }
      });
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


def parse_exam_prefix(source):
    """Return exam metadata and the remaining textbook part of a source string."""
    m = re.match(r"^(\d{4})年执业医师真题（考生回忆版）·", source)
    if m:
        year = m.group(1)
        return {"year": year, "label": f"{year}年真题（回忆版）", "originNo": None, "textbook": source[m.end():]}
    m = re.match(r"^(\d{4})年河北医科大学(\d{4})级一阶段原题（第(\d+)题）·", source)
    if m:
        year, grade, no = m.group(1), m.group(2), int(m.group(3))
        return {"year": year, "label": f"{year}年河北医科大学{grade}级一阶段原题", "originNo": no, "textbook": source[m.end():]}
    return {"year": None, "label": "", "originNo": None, "textbook": source}


def split_exam_prefix(source):
    parsed = parse_exam_prefix(source)
    return parsed["year"], parsed["textbook"]


def parse_source(source, chapters, label):
    _, textbook_source = split_exam_prefix(source)
    m = re.match(r"^(人卫版《.+》第(?:10|8)版)·(.+)·p(\d+)$", textbook_source)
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
    sections = {"POINTS": [], "QUESTIONS": [], "B1GROUPS": [], "B1QUESTIONS": []}
    current = None
    for raw in text.splitlines():
        s = raw.strip()
        if s.startswith("#SUBJECT|"):
            continue
        if s in ("#POINTS", "#QUESTIONS", "#B1GROUPS", "#B1QUESTIONS"):
            current = s[1:]
            continue
        if current:
            if s and not s.startswith("id|chapter|") and not s.startswith("#"):
                sections[current].append(s)
    p_rows = parse_section(sections["POINTS"], 9, f"{path.name} POINTS")
    q_rows = parse_section(sections["QUESTIONS"], 13, f"{path.name} QUESTIONS")
    g_rows = parse_section(sections["B1GROUPS"], 7, f"{path.name} B1GROUPS")
    b_rows = parse_section(sections["B1QUESTIONS"], 8, f"{path.name} B1QUESTIONS")

    chapters, chapter_by_label = build_chapter_map(key)
    used_labels = set()
    points, questions, point_ids, question_ids = [], [], set(), set()
    groups = {}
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
            raise ValueError(f"题目 {qid} 题型只能是 A1/A2（B1 请写入 B1QUESTIONS）")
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
        exam_info = parse_exam_prefix(source)
        questions.append({
            "id": qid, "subject": name, "subjectKey": key, "chapter": chap["label"], "chapterKey": chap["key"],
            "type": qtype, "stem": stem, "options": [a, b, c, d, e],
            "answer": "ABCDE".index(answer), "explanation": explanation,
            "pointId": point_id, "source": source,
            "examYear": exam_info["year"],
            "examLabel": exam_info["label"],
            "originNo": exam_info["originNo"],
        })

    # B1 共用选项组：组内共用 A-E 选项，但每个小题可有独立答案、考点与解析
    for row in g_rows:
        gid, gtitle, a, b, c, d, e = row
        if gid in groups:
            raise ValueError(f"B1 组编号重复：{gid}")
        if len({re.sub(r'\s+', '', o) for o in (a, b, c, d, e)}) != 5:
            raise ValueError(f"B1 组 {gid} 存在重复选项")
        groups[gid] = {"id": gid, "subjectKey": key, "subject": name, "title": gtitle,
                       "options": [a, b, c, d, e], "questionIds": []}

    for row in b_rows:
        qid, chapter, gid, stem, answer, explanation, point_id, source = row
        if not re.fullmatch(rf"{prefix}-q\d{{2,3}}", qid):
            raise ValueError(f"B1 题目编号格式错误：{qid}")
        if qid in question_ids:
            raise ValueError(f"题目编号重复：{qid}")
        question_ids.add(qid)
        if gid not in groups:
            raise ValueError(f"B1 题目 {qid} 引用的共用选项组不存在：{gid}")
        if answer not in ("A", "B", "C", "D", "E"):
            raise ValueError(f"B1 题目 {qid} 答案只能是 A-E")
        if point_id not in point_ids:
            raise ValueError(f"B1 题目 {qid} 关联的考点不存在：{point_id}")
        if clean_chapter(chapter) not in chapter_by_label:
            raise ValueError(f"B1 题目 {qid} 章节不在规范章节表中：{chapter}")
        chap = chapter_by_label[clean_chapter(chapter)]
        src_chap, _ = parse_source(source, chapters, f"B1 题目 {qid}")
        if chap["key"] != src_chap["key"]:
            raise ValueError(f"B1 题目 {qid} 章节 {chap['label']} 与来源所在章节 {src_chap['label']} 不一致")
        used_labels.add(chap["label"])
        g = groups[gid]
        g["questionIds"].append(qid)
        exam_info = parse_exam_prefix(source)
        questions.append({
            "id": qid, "subject": name, "subjectKey": key, "chapter": chap["label"], "chapterKey": chap["key"],
            "type": "B1", "stem": stem, "options": list(g["options"]),
            "answer": "ABCDE".index(answer), "explanation": explanation,
            "pointId": point_id, "source": source,
            "groupId": gid, "groupTitle": g["title"],
            "examYear": exam_info["year"],
            "examLabel": exam_info["label"],
            "originNo": exam_info["originNo"],
        })

    for gid, g in groups.items():
        n = len(g["questionIds"])
        if not 2 <= n <= 4:
            raise ValueError(f"B1 组 {gid} 题量应为 2～4 题，实际 {n}")

    pmap = {p["id"]: p for p in points}
    for q in questions:
        if q["chapterKey"] != pmap[q["pointId"]]["chapterKey"]:
            cross_chapter.append(q["id"])

    return {
        "key": key, "name": name, "textbook": textbook, "file": path.name,
        "chapters": [{"key": c["key"], "label": c["label"]} for c in chapters if c["label"] in used_labels],
        "points": points, "questions": questions,
        "b1Groups": list(groups.values()),
        "crossChapterQuestions": cross_chapter,
    }


def main():
    subjects = []
    all_p, all_q = [], []
    b1_options, b1_group_sizes = {}, {}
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
        bp = EXAM_BLUEPRINT[key]
        a1_count = sum(1 for q in subj["questions"] if q["type"] == "A1")
        b1_count = sum(1 for q in subj["questions"] if q["type"] == "B1")
        if a1_count < bp["a1"] or a2_count < bp["a2"] or b1_count < bp["b1"]:
            raise ValueError(f"{name} 题量不足以支持整卷模考蓝图：A1 {a1_count}/{bp['a1']}，A2 {a2_count}/{bp['a2']}，B1 {b1_count}/{bp['b1']}")
        group_sizes = [len(g["questionIds"]) for g in subj["b1Groups"]]
        # B1 软配额：以完整共用选项组抽取，单科 B1 可在基准配额 ±4 题内浮动，同科 A1 反向补差（基准 A1 还有 ±2 抖动）
        SOFT_LIMIT = 4
        feasible = []
        covered = set()
        for mask in range(1, 1 << len(group_sizes)):
            b1_sum = sum(group_sizes[i] for i in range(len(group_sizes)) if mask >> i & 1)
            d = b1_sum - bp["b1"]
            if abs(d) > SOFT_LIMIT:
                continue
            if bp["a1"] - d - 2 < 0 or bp["a1"] - d + 2 > a1_count:
                continue
            feasible.append((mask, d))
            for i in range(len(group_sizes)):
                if mask >> i & 1:
                    covered.add(i)
        if not feasible or len(covered) != len(group_sizes):
            lost = [subj["b1Groups"][i]["id"] for i in range(len(group_sizes)) if i not in covered]
            raise ValueError(f"{name} 有 B1 共用选项组在软配额（±{SOFT_LIMIT} 题）下永远抽不到：{', '.join(lost) or '无可用组合'}（现有组大小 {group_sizes}）")
        b1_options[key] = feasible
        b1_group_sizes[key] = group_sizes
        for p in subj["points"]:
            if not re.match(r"^人卫版《.+》第(?:10|8)版·.+·p\d+$", p["source"]):
                raise ValueError(f"考点 {p['id']} 来源未标注教材版次/章节/印刷页：{p['source']}")
        for q in subj["questions"]:
            if not re.match(r"^(?:(?:\d{4}年执业医师真题（考生回忆版）|\d{4}年河北医科大学\d{4}级一阶段原题（第\d+题）)·)?人卫版《.+》第(?:10|8)版·.+·p\d+$", q["source"]):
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

    # B1 软配额全局配平校验：每个组合都要能与其他学科的差值抵消，保证全卷 A1 150 / A2 20 / B1 30、总题数 200 不变
    def other_delta_sums(exclude_key):
        reach = {0}
        for k2, opts in b1_options.items():
            if k2 == exclude_key:
                continue
            ds = {d for _, d in opts}
            reach = {x + d for x in reach for d in ds}
        return reach

    total_delta = {0}
    for opts in b1_options.values():
        ds = {d for _, d in opts}
        total_delta = {x + d for x in total_delta for d in ds}
    if 0 not in total_delta:
        raise ValueError("B1 软配额无法在全卷范围内配平（ΣB1 偏差无法回到 0）")
    for key, opts in b1_options.items():
        other = other_delta_sums(key)
        n_groups = len(b1_group_sizes[key])
        covered = set()
        for mask, d in opts:
            if -d in other:
                for i in range(n_groups):
                    if mask >> i & 1:
                        covered.add(i)
        if len(covered) != n_groups:
            raise ValueError(f"{key} 有 B1 组无法出现在全卷配平的抽组方案中（现有组大小 {b1_group_sizes[key]}）")

    # 题干全局去重（忽略标点与空白）
    seen_stems = {}
    for q in all_q:
        norm = re.sub(r"[，。？、；：\s（）()\"'“”‘’]", "", q["stem"])
        if norm in seen_stems:
            raise ValueError(f"题目题干重复：{seen_stems[norm]} 与 {q['id']}：{q['stem']}")
        seen_stems[norm] = q["id"]

    # 防止“正确项明显最长”的应试线索：统计并阻断 ≥6 字的差距（B1 为整组共用选项，原卷真题保持原文，均不适用该线索检测）
    cue6 = []
    for q in all_q:
        if q["type"] == "B1" or q.get("originNo"):
            continue
        ans_len = stripped_len(q["options"][q["answer"]])
        other_max = max(stripped_len(o) for i, o in enumerate(q["options"]) if i != q["answer"])
        if ans_len - other_max >= 6:
            cue6.append((q["id"], ans_len - other_max))
    if cue6:
        raise ValueError("以下题目正确项仍明显长于干扰项（≥6字）：" + ", ".join(f"{i}+{m}" for i, m in cue6[:8]))

    a1_total = sum(1 for q in all_q if q["type"] == "A1")
    a2_total = sum(1 for q in all_q if q["type"] == "A2")
    b1_total = sum(1 for q in all_q if q["type"] == "B1")
    b1_group_count = sum(len(s["b1Groups"]) for s in subjects)
    bp_total = sum(v["total"] for v in EXAM_BLUEPRINT.values())
    bp_a1 = sum(v["a1"] for v in EXAM_BLUEPRINT.values())
    bp_a2 = sum(v["a2"] for v in EXAM_BLUEPRINT.values())
    bp_b1 = sum(v["b1"] for v in EXAM_BLUEPRINT.values())
    if (bp_total, bp_a1, bp_a2, bp_b1) != (200, 150, 20, 30):
        raise ValueError(f"模考蓝图配比错误：{bp_total}/{bp_a1}/{bp_a2}/{bp_b1}")
    for s in subjects:
        if EXAM_BLUEPRINT[s["key"]]["total"] != sum(EXAM_BLUEPRINT[s["key"]][k] for k in ("a1", "a2", "b1")):
            raise ValueError(f"模考蓝图学科小计不一致：{s['key']}")
    if len(all_p) < 450:
        raise ValueError(f"考点总数异常偏少：{len(all_p)}")
    if a2_total < 120:
        raise ValueError(f"A2 病例题总数偏少：{a2_total}")
    if b1_total < 30:
        raise ValueError(f"B1 共用选项题总数偏少：{b1_total}")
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
            "a1Count": a1_total,
            "a2Count": a2_total,
            "b1Count": b1_total,
            "b1GroupCount": b1_group_count,
            "mnemonicCount": mnemonic_count,
            "examBlueprint": {
                "total": 200, "a1": 150, "a2": 20, "b1": 30,
                "durationMin": 120, "pointsPerQuestion": 0.5, "totalScore": 100,
                "subjectJitter": 2,
                "b1SoftLimit": 4,
                "subjects": EXAM_BLUEPRINT,
                "note": "分科与题型配额完全对齐 2026 年河北医科大学 2024 级临床医学类第一阶段考试原卷：解剖 21（A1 16/A2 2/B1 3）、生理 26（19/3/4）、生化 18（13/2/3）、免疫 23（18/1/4）、微生物 22（16/3/3）、病理 27（20/3/4）、病理生理 23（18/2/3）、药理 40（30/4/6）。每次组卷各科 A1 可在基准配额上 ±2 题小幅浮动；B1 以完整共用选项组抽取，单科 B1 可在基准配额 ±4 题内浮动，同科 A1 反向补差保持学科总题量不变；全卷 8 科联合配平，A1 150 题、A2 20 题、B1 30 题与总题数 200 题不变。",
            },
            "scopeNote": "考纲范围：药理抗菌药物章节（第三十九至四十八章）不考并已删除；病理生理学已补充第十七章肝功能不全、第十八章肾功能不全，第十九至二十章（脑功能不全及多器官功能障碍）不考；不补充局部解剖学内容。",
            "textbookEditions": [
                "《系统解剖学》第10版", "《生理学》第10版", "《生物化学与分子生物学》第10版",
                "《病理学》第10版", "《医学免疫学》第8版", "《医学微生物学》第10版",
                "《药理学》第10版", "《病理生理学》第10版",
            ],
            "disclaimer": "内容以人卫版 8 本教材（《系统解剖学》《生理学》《生物化学与分子生物学》《病理学》《药理学》《病理生理学》《医学微生物学》第10版，《医学免疫学》第8版）为依据，逐条对照教材正文核对并标注章节与印刷页码；题库含 2026 年河北医科大学 2024 级临床医学类第一阶段考试全部 200 道原题（按人卫版教材逐题核定答案与解析，原题题干和选项保持原样、个别原卷瑕疵在解析中注明），并配套原创 A1/A2/B1 练习及标注年份的执业医师考试考生回忆版真题（非官方原卷）；仅供复习参考，临床决策请以最新指南和教材为准。",
        },
        "subjects": [{
            "key": s["key"], "name": s["name"], "textbook": s["textbook"],
            "chapters": s["chapters"],
            "pointCount": len(s["points"]), "questionCount": len(s["questions"]),
            "a1Count": sum(1 for q in s["questions"] if q["type"] == "A1"),
            "a2Count": sum(1 for q in s["questions"] if q["type"] == "A2"),
            "b1Count": sum(1 for q in s["questions"] if q["type"] == "B1"),
            "examQuota": EXAM_BLUEPRINT[s["key"]],
        } for s in subjects],
        "points": all_p,
        "questions": all_q,
    }
    BUILD.mkdir(exist_ok=True)
    (BUILD / "content.json").write_text(json.dumps(content, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    distinct_long = sum(1 for q in all_q if q["type"] != "B1" and stripped_len(q["options"][q["answer"]]) > max(
        stripped_len(o) for i, o in enumerate(q["options"]) if i != q["answer"]))
    (BUILD / "vocab_report.json").write_text(json.dumps({
        "version": VERSION,
        "subjects": [{"name": s["name"], "points": len(s["points"]), "questions": len(s["questions"]),
                      "a1": sum(1 for q in s["questions"] if q["type"] == "A1"),
                      "a2": sum(1 for q in s["questions"] if q["type"] == "A2"),
                      "b1": sum(1 for q in s["questions"] if q["type"] == "B1"),
                      "b1Groups": len(s["b1Groups"]),
                      "mnemonics": sum(1 for p in s["points"] if p["mnemonic"]),
                      "textbook": s["textbook"]} for s in subjects],
        "totalPoints": len(all_p), "totalQuestions": len(all_q), "a1": a1_total, "a2": a2_total, "b1": b1_total,
        "b1Groups": b1_group_count,
        "a2Share": round(a2_total / len(all_q) * 100, 1),
        "mnemonics": mnemonic_count,
        "optionCueUniqueLong": distinct_long,
        "optionCueGap6": 0,
        "examBlueprint": content["meta"]["examBlueprint"],
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (BUILD / "metadata_audit.json").write_text(json.dumps({
        "version": VERSION,
        "chapterKeyStrategy": "每科按教材章节表生成稳定 chapterKey，展示统一使用规范章节名",
        "points": len(all_p), "questions": len(all_q),
        "crossChapterQuestions": sorted([qid for s in subjects for qid in s["crossChapterQuestions"]]),
        "b1Groups": b1_group_count, "b1Questions": b1_total,
        "sourceValidation": "全部考点、A1/A2 与 B1 题目均通过版次/章节/页码区间校验",
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    (BUILD / "verification_report.json").write_text(json.dumps({
        "version": VERSION,
        "checks": ["考点数 50–125/科", "每考点≥2题", "A2≥14/科", "题干全局去重", "选项无重复",
                   "考点章节与来源章节一致", "题目章节与来源章节一致", "来源章节与教材页码范围一致",
                   "来源含版次/章节/印刷页", "正确项最长线索差距≥6字=0（A1/A2）", "口诀≥140条",
                   "B1 共用选项组 2–4 题/组且选项不重复", "模考蓝图 200 题 = A1 150 + A2 20 + B1 30 可行"],
        "points": len(all_p), "questions": len(all_q), "a1": a1_total, "a2": a2_total, "b1": b1_total,
        "b1Groups": b1_group_count,
        "a2Share": round(a2_total / len(all_q) * 100, 1), "mnemonics": mnemonic_count,
        "optionCueUniqueLong": distinct_long, "optionCueGap6": 0,
        "sourcePages": len(all_p) + len(all_q),
        "origin2026Questions": sum(1 for q in all_q if q.get("originNo")),
        "origin2026Numbers": sorted(q["originNo"] for q in all_q if q.get("originNo")) == list(range(1, 201)),
        "examBlueprint": {k: content["meta"]["examBlueprint"][k] for k in ("total", "a1", "a2", "b1", "durationMin", "pointsPerQuestion", "totalScore")},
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
    write_pwa(VERSION, build_hash, len(all_p), len(all_q), b1_total)
    print(f"BUILT {OUT} bytes={OUT.stat().st_size} subjects={len(subjects)} points={len(all_p)} questions={len(all_q)} a1={a1_total} a2={a2_total} b1={b1_total} groups={b1_group_count} version={VERSION} pwa={build_hash}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("BUILD ERROR:", exc, file=sys.stderr)
        sys.exit(1)