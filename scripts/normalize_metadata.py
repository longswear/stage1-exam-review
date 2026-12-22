#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""One-off metadata audit/normalization for data/*.psv (v5.7.0).

Rules:
  * every point/question chapter is a canonical textbook chapter label
  * point.chapter == chapter range containing point.source page
  * question.chapter == chapter range containing question.source page
  * source label always matches the chapter range containing its page
  * questions may legitimately cite a different chapter than their linked point
    (cross-chapter evidence); those links are recorded in build/metadata_audit.json
"""
import json
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
BUILD = ROOT / "build"
CHAPTERS = json.loads((DATA / "chapters.json").read_text(encoding="utf-8"))

SUBJECTS = [
    ("01-anatomy.psv", "anatomy", "解剖学"),
    ("02-physiology.psv", "physiology", "生理学"),
    ("03-biochem.psv", "biochemistry", "生物化学"),
    ("04-pathology.psv", "pathology", "病理学"),
    ("05-immunology.psv", "immunology", "免疫学"),
    ("06-microbiology.psv", "microbiology", "微生物学"),
    ("07-pharmacology.psv", "pharmacology", "药理学"),
    ("08-pathophysiology.psv", "pathophysiology", "病理生理学"),
]

# Old coarse chapter label -> textbook chapter name (subject-specific).
COARSE = {
    "anatomy": {
        "骨学": "运动系统", "肌学": "运动系统", "消化系统": "消化系统",
        "呼吸系统": "呼吸系统", "泌尿系统": "泌尿系统", "生殖系统": "生殖系统",
        "内分泌系统": "内分泌系统", "心血管系统": "脉管系统", "淋巴系统": "脉管系统",
        "感觉器": "感觉器", "神经系统": "神经系统", "周围神经": "神经系统",
    },
    "biochemistry": {
        "蛋白质的结构与功能": "蛋白质的结构与功能", "核酸的结构与功能": "核酸的结构与功能",
        "酶": "酶与酶促反应", "维生素与辅酶": "维生素", "维生素": "维生素",
        "糖代谢": "糖代谢", "生物氧化": "生物氧化", "脂质代谢": "脂质代谢",
        "氨基酸代谢": "氨基酸代谢", "核苷酸代谢": "核苷酸代谢",
        "DNA的生物合成": "DNA的合成", "DNA损伤与修复": "DNA损伤和损伤修复",
        "RNA的生物合成": "RNA的生物合成", "蛋白质的生物合成": "蛋白质的合成",
        "基因表达调控": "基因表达调控", "肝的生化": "肝的生物化学",
        "分子生物学技术": "常用的分子生物学技术",
    },
    "pathology": {
        "细胞和组织的适应与损伤": "细胞和组织的适应与损伤", "损伤的修复": "损伤的修复",
        "局部血液循环障碍": "局部血液循环障碍", "炎症": "炎症", "肿瘤": "肿瘤",
        "心血管系统疾病": "心血管系统疾病", "呼吸系统疾病": "呼吸系统疾病",
        "消化系统疾病": "消化系统疾病", "泌尿系统疾病": "泌尿系统疾病",
        "生殖系统及乳腺疾病": "生殖系统和乳腺疾病", "淋巴造血系统疾病": "淋巴造血系统疾病",
        "内分泌系统疾病": "内分泌系统疾病",
    },
    "pathophysiology": {
        "疾病概论": "疾病概论", "水电解质代谢紊乱": "水、电解质代谢紊乱",
        "酸碱平衡紊乱": "酸碱平衡紊乱", "缺氧": "缺氧", "发热": "发热", "应激": "应激",
        "缺血-再灌注损伤": "缺血-再灌注损伤", "休克": "休克",
        "弥散性血管内凝血": "凝血与抗凝血平衡紊乱", "心功能障碍": "心功能不全",
        "呼吸功能障碍": "肺功能不全", "肝功能障碍": "肝功能不全",
        "肾功能障碍": "肾功能不全", "脑功能障碍": "脑功能不全",
        "多器官功能障碍综合征": "多器官功能障碍",
    },
    "immunology": {
        "免疫学概论": "医学免疫学概论", "免疫器官和组织": "医学免疫学概论",
        "抗原": "抗原", "体液免疫": "B淋巴细胞和抗体介导的体液免疫应答",
        "超敏反应": "超敏反应", "免疫耐受": "免疫耐受", "自身免疫病": "自身免疫病",
        "免疫缺陷病": "免疫缺陷病", "移植免疫": "移植免疫",
        "免疫学防治": "疫苗与免疫预防", "免疫学检测": "免疫学检测和诊断技术",
        "抗原提呈": "抗原的加工处理和提呈",
    },
    "pharmacology": {
        "解热镇痛抗炎药": "解热镇痛抗炎药和抗痛风药", "利尿药与脱水药": "利尿药",
        "血液系统药": "作用于血液及造血系统的药物", "消化系统药": "作用于消化系统的药物",
        "呼吸系统药": "作用于呼吸系统的药物", "抗菌药物总论": "抗菌药物概论",
        "β-内酰胺类": "β-内酰胺类抗生素", "大环内酯类": "大环内酯类、林可霉素类及多肽类抗生素",
        "氨基糖苷类": "氨基糖苷类抗生素", "四环素与氯霉素": "四环素类及氯霉素类",
        "喹诺酮类": "人工合成抗菌药", "抗结核药": "抗结核药及抗麻风病药",
        "抗真菌药": "抗真菌药", "抗病毒药": "抗病毒药", "抗肿瘤药": "抗恶性肿瘤药",
        "抗组胺药": "影响自体活性物质的药物",
    },
}

# Reviewed point chapter overrides where the course chapter differs from the old label.
POINT_CHAPTER_OVERRIDE = {
    "anat-05": "第三章 呼吸系统",
    "anat-68": "第九章 神经系统",
    "biochem-02": "第九章 氨基酸代谢",
    "immun-06": "第十九章 疫苗与免疫预防",
    "immun-22": "第七章 T淋巴细胞介导的细胞免疫应答",
    "immun-38": "第十五章 肿瘤免疫",
    "immun-60": "第七章 T淋巴细胞介导的细胞免疫应答",
    "micro-08": "第六章 细菌的耐药性",
    "pharm-23": "第二十三章 作用于肾素-血管紧张素系统的药物",
    "pharm-58": "第二十五章 抗高血压药",
    "pharm-67": "第四十一章 大环内酯类、林可霉素类及多肽类抗生素",
    "path-50": "第十八章 传染病",
    "path-67": "第十四章 生殖系统和乳腺疾病",
    "patho-36": "第八章 酸碱平衡紊乱",
    "phys-112": "第九章 感觉器官的功能",
    "phys-114": "第九章 感觉器官的功能",
}

# Reviewed point source page corrections (page found in the linked textbook chapter).
POINT_PAGE_FIX = {
    "anat-13": 70,
    "phys-39": 235,
    "biochem-02": 193,
    "biochem-15": 49,
    "biochem-31": 177,
    "path-15": 72,
    "path-17": 75,
    "path-50": 344,
    "immun-22": 84,
    "immun-38": 167,
    "immun-60": 85,
    "micro-08": 60,
    "pharm-04": 13,
    "pharm-23": 203,
    "pharm-58": 223,
    "patho-05": 77,
    "patho-25": 166,
    "patho-35": 204,
}

SRC_RE = re.compile(r"^(人卫版《.+》第(?:10|8)版)·(.+)·p(\d+)$")


def clean(text):
    return re.sub(r"[\s\u3000\x00]+", "", text)


def build_index(key):
    by_label, by_name, chapters = {}, {}, []
    for i, c in enumerate(CHAPTERS[key]["chapters"], 1):
        label = f"{c['num']} {c['name']}"
        by_label[clean(label)] = label
        by_name[clean(c["name"])] = label
        chapters.append({"key": f"{key[:4]}-ch{i:02d}", "label": label, "start": c["start"], "end": c["end"]})
    return by_label, by_name, chapters


def actual_chapter(chapters, page):
    for c in chapters:
        if c["start"] <= page <= c["end"]:
            return c["label"]
    return None


def parse_source(s):
    m = SRC_RE.match(s)
    if not m:
        raise ValueError("bad source: " + s)
    return m.group(1), int(m.group(3))


def choose_point_chapter(key, pid, old_chapter, src_page, chapters, by_label, by_name):
    if pid in POINT_CHAPTER_OVERRIDE:
        return POINT_CHAPTER_OVERRIDE[pid]
    if clean(old_chapter) in by_label:  # already a full official chapter label
        return by_label[clean(old_chapter)]
    name = COARSE.get(key, {}).get(old_chapter)
    if name and clean(name) in by_name:
        return by_name[clean(name)]
    # coarse multi-chapter groups (immunology/pharmacology/microbiology): trust the source page
    return actual_chapter(chapters, src_page)


def main():
    BUILD.mkdir(exist_ok=True)
    audit = {
        "generatedAt": datetime.now().isoformat(timespec="seconds"),
        "rules": [
            "考点章节与考点来源页码所在教材章节一致",
            "题目章节与题目来源页码所在教材章节一致",
            "来源中的章节名与页码所在教材章节一致",
            "题目可跨章引用关联考点，跨章引用单独列出",
        ],
        "subjects": [], "pointChapterFixes": [], "pointSourceFixes": [],
        "questionChapterFixes": [], "sourceLabelFixes": [],
        "crossChapterQuestions": [], "unresolved": [],
    }

    for filename, key, name in SUBJECTS:
        path = DATA / filename
        raw_lines = path.read_text(encoding="utf-8").splitlines()
        by_label, by_name, chapters = build_index(key)
        backup = path.with_suffix(".psv.v560.bak")
        if not backup.exists():
            backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")

        section = None
        out_lines, points, questions = [], [], []
        for raw in raw_lines:
            s = raw.strip()
            if s.startswith("#SUBJECT|"):
                out_lines.append(raw)
                continue
            if s == "#POINTS":
                section = "POINTS"
                out_lines.append(raw)
                continue
            if s == "#QUESTIONS":
                section = "QUESTIONS"
                out_lines.append(raw)
                continue
            if not s or s.startswith("id|") or s.startswith("#"):
                out_lines.append(raw)
                continue
            parts = [p.strip() for p in raw.split("|")]
            if section == "POINTS":
                pid, old_chapter, title, level, front, back, keywords, mnemonic, source = parts
                prefix, page = parse_source(source)
                old_actual = actual_chapter(chapters, page)
                new_page = POINT_PAGE_FIX.get(pid, page)
                canon = choose_point_chapter(key, pid, old_chapter, new_page, chapters, by_label, by_name)
                if not canon:
                    raise ValueError(f"{pid} 无法确定规范章节")
                new_actual = actual_chapter(chapters, new_page)
                if new_actual != canon:
                    raise ValueError(f"{pid} 章节 {canon} 与页码 p{new_page} 所在章节 {new_actual} 不一致")
                if old_chapter != canon:
                    audit["pointChapterFixes"].append({"id": pid, "from": old_chapter, "to": canon})
                if new_page != page:
                    audit["pointSourceFixes"].append({"id": pid, "fromPage": page, "toPage": new_page, "fromChapter": old_actual, "toChapter": canon})
                new_source = f"{prefix}·{canon}·p{new_page}"
                if clean(source) != clean(new_source):
                    audit["sourceLabelFixes"].append({"id": pid, "from": source, "to": new_source})
                row = [pid, canon, title, level, front, back, keywords, mnemonic, new_source]
                points.append({"id": pid, "chapter": canon, "page": new_page, "source": new_source})
                out_lines.append("|".join(row))
            elif section == "QUESTIONS":
                qid, old_chapter, qtype, stem, a, b, c, d, e, answer, explanation, point_id, source = parts
                prefix, page = parse_source(source)
                actual = actual_chapter(chapters, page)
                if not actual:
                    raise ValueError(f"{qid} 页码 p{page} 不在任何章节范围内")
                if clean(old_chapter) != clean(actual):
                    audit["questionChapterFixes"].append({"id": qid, "from": old_chapter, "to": actual})
                new_source = f"{prefix}·{actual}·p{page}"
                if clean(source) != clean(new_source):
                    audit["sourceLabelFixes"].append({"id": qid, "from": source, "to": new_source})
                row = [qid, actual, qtype, stem, a, b, c, d, e, answer, explanation, point_id, new_source]
                questions.append({"id": qid, "chapter": actual, "page": page, "pointId": point_id, "source": new_source})
                out_lines.append("|".join(row))

        # audit cross-chapter links & unresolved
        pmap = {p["id"]: p for p in points}
        cross = 0
        for q in questions:
            p = pmap[q["pointId"]]
            if p["chapter"] != q["chapter"]:
                cross += 1
                audit["crossChapterQuestions"].append({
                    "id": q["id"], "questionChapter": q["chapter"], "questionPage": q["page"],
                    "pointId": p["id"], "pointChapter": p["chapter"], "pointPage": p["page"],
                })
            if q["chapter"] != actual_chapter(chapters, q["page"]):
                audit["unresolved"].append(q["id"])
        for p in points:
            if p["chapter"] != actual_chapter(chapters, p["page"]):
                audit["unresolved"].append(p["id"])

        path.write_text("\n".join(out_lines) + "\n", encoding="utf-8")
        used = {c["label"] for c in chapters if any(p["chapter"] == c["label"] for p in points) or any(q["chapter"] == c["label"] for q in questions)}
        audit["subjects"].append({
            "subject": name, "points": len(points), "questions": len(questions),
            "chaptersUsed": [c["label"] for c in chapters if c["label"] in used],
            "crossChapterQuestions": cross,
        })
        print(f"{name}: points={len(points)} questions={len(questions)} chaptersUsed={len(used)} crossChapterQ={cross}")

    if audit["unresolved"]:
        print("UNRESOLVED:", audit["unresolved"], file=sys.stderr)
        sys.exit(1)
    (BUILD / "metadata_audit.json").write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("FIXES pointChapter=%d pointSource=%d questionChapter=%d sourceLabel=%d crossChapterQ=%d" % (
        len(audit["pointChapterFixes"]), len(audit["pointSourceFixes"]),
        len(audit["questionChapterFixes"]), len(audit["sourceLabelFixes"]),
        len(audit["crossChapterQuestions"])))


if __name__ == "__main__":
    main()