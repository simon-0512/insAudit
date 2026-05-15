#!/usr/bin/env python3
"""
build_knowledge_base.py

Parses three extracted markdown regulatory documents and produces a structured
JSON file at data/regulations.json.

Source documents:
1. 保险销售行为管理办法.md
2. 互联网保险业务监管办法.md
3. 金融产品网络营销管理办法.md
"""

import json
import re
from pathlib import Path

# Base paths
BASE_DIR = Path("/Users/simon/Desktop/QA20260515")
DOCS_DIR = BASE_DIR / "docs_extracted"
OUTPUT_PATH = BASE_DIR / "data" / "regulations.json"

# Document configurations
DOCUMENTS = [
    {
        "filename": "保险销售行为管理办法.md",
        "short_name": "保险销售行为管理办法",
        "doc_id": "doc1",
    },
    {
        "filename": "互联网保险业务监管办法.md",
        "short_name": "互联网保险业务监管办法",
        "doc_id": "doc2",
    },
    {
        "filename": "金融产品网络营销管理办法.md",
        "short_name": "金融产品网络营销管理办法",
        "doc_id": "doc3",
    },
]

# Keyword categories and their trigger patterns
KEYWORD_RULES = [
    ("虚假宣传", [r"虚假", r"不实陈述", r"不真实", r"欺诈", r"欺骗"]),
    ("夸大宣传", [r"夸大", r"夸⼤", r"片面宣传", r"⽚⾯宣传", r"片⾯.*宣传"]),
    ("夸大收益", [r"夸大.*收益", r"夸⼤.*收益", r"保单利益.*不确定"]),
    ("承诺保本", [r"保本", r"承诺收益", r"承诺承担损失", r"限定损失", r"暗示.*保本"]),
    ("资质要求", [r"许可证", r"备案", r"资质", r"执业", r"从业资质", r"业务许可"]),
    ("风险提示", [r"风险提示", r"⻛险提示", r"风险.*告知", r"⻛险.*告知",
                  r"风险承受能力", r"⻛险承受能⼒"]),
    ("信息披露", [r"信息披露", r"披露", r"公示", r"告知义务"]),
    ("强制搭售", [r"强制搭售", r"默认勾选", r"默认.*选", r"强制.*搭", r"限制取消"]),
    ("代言限制", [r"代言", r"推荐.*证明", r"明星", r"演艺",
                  r"学术机构.*推荐", r"专业人士.*推荐"]),
    ("个人信息保护", [r"个人信息", r"个⼈信息", r"信息泄露", r"信息安全",
                      r"数据安全", r"数据保护", r"隐私"]),
    ("适当性管理", [r"适当性", r"风险承受能力", r"⻛险承受能⼒",
                    r"分级", r"分类分级", r"合适.*产品"]),
    ("禁止用语", [r"不得", r"禁止", r"严禁"]),
    ("误导销售", [r"误导", r"引人误解", r"引⼈误解", r"偷换概念", r"不当类比"]),
    ("营销规范", [r"营销宣传", r"宣传.*管理", r"广告"]),
    ("消费者权益", [r"消费者.*权益", r"知情权", r"自主选择权", r"⾃主选择权"]),
    ("可回溯管理", [r"可回溯", r"录音", r"录像", r"录⾳"]),
    ("退保管理", [r"退保", r"犹豫期"]),
]


def normalize_text(text: str) -> str:
    """Normalize variant Unicode characters commonly found in PDF extractions."""
    replacements = {
        "⼀": "一", "⼆": "二", "⼈": "人", "⼤": "大",
        "⼯": "工", "⼝": "口", "⼦": "子", "⼥": "女",
        "⼩": "小", "⼭": "山", "⼏": "几", "⼴": "广",
        "⻔": "门", "⻋": "车", "⻓": "长", "⻛": "风",
        "⻜": "飞", "⻝": "食", "⻢": "马", "⻥": "鱼",
        "⻦": "鸟", "⻩": "黄", "⿊": "黑", "⿁": "鬼",
        "⾏": "行", "⾃": "自", "⾄": "至", "⾦": "金",
        "⾮": "非", "⾯": "面", "⾳": "音", "⾸": "首",
        "⻅": "见", "⻉": "贝", "⽂": "文", "⽅": "方",
        "⽕": "火", "⽔": "水", "⽊": "木", "⽯": "石",
        "⽬": "目", "⽥": "田", "⽲": "禾", "⽩": "白",
        "⽪": "皮", "⽿": "耳", "⾁": "肉", "⾍": "虫",
        "⾎": "血", "⾐": "衣", "⾔": "言", "⾓": "角",
        "⾖": "豆", "⾕": "谷", "⾝": "身", "⻆": "角",
        "⻘": "青", "⻬": "齐", "⽣": "生", "⽤": "用",
        "⽴": "立", "⽰": "示", "⽹": "网", "⽺": "羊",
        "⽻": "羽", "⽼": "老", "⾜": "足", "⾟": "辛",
        "⾣": "酉", "⾥": "里", "⾨": "门", "⾩": "阜",
        "⾬": "雨", "⾴": "页", "⾵": "风", "⾶": "飞",
        "⾷": "食", "⾹": "香", "⾺": "马", "⾻": "骨",
        "⾼": "高", "⻁": "虎", "⻄": "西", "⻊": "足",
        "⽇": "日", "⽉": "月", "⼼": "心", "⼿": "手",
        "⽑": "毛", "⽓": "气", "⽚": "片", "⽄": "斤",
        "⽃": "斗", "⽋": "欠", "⽌": "止", "⽐": "比",
        "⽖": "爪", "⽗": "父", "⽝": "犬", "⽡": "瓦",
        "⽢": "甘", "⽮": "矢", "⽳": "穴", "⽵": "竹",
        "⽶": "米", "⽷": "丝", "⽸": "缶", "⽽": "而",
        "⾂": "臣", "⾆": "舌", "⾈": "舟", "⾊": "色",
        "⾗": "豕", "⾙": "贝", "⾚": "赤", "⾛": "走",
        "⾞": "车", "⾠": "辰", "⾢": "邑", "⾤": "采",
        "⾧": "长", "⾪": "隶", "⾫": "隹", "⾰": "革",
        "⾲": "韭", "⿏": "鼠", "⿐": "鼻", "⼋": "八",
        "⼗": "十",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def extract_keywords(content: str) -> list:
    """Extract compliance-relevant keywords from article content using rule-based approach."""
    keywords = []
    normalized = normalize_text(content)

    for keyword, patterns in KEYWORD_RULES:
        for pattern in patterns:
            if re.search(pattern, normalized):
                if keyword not in keywords:
                    keywords.append(keyword)
                break

    # Extract specific prohibition phrases
    prohibition_patterns = re.findall(r"不得(.{2,8}?)(?:[，。；,;])", normalized)
    for phrase in prohibition_patterns:
        phrase = phrase.strip()
        if any(w in phrase for w in ["虚假", "不实"]):
            if "虚假宣传" not in keywords:
                keywords.append("虚假宣传")
        if any(w in phrase for w in ["夸大", "片面"]):
            if "夸大宣传" not in keywords:
                keywords.append("夸大宣传")
        if any(w in phrase for w in ["搭售", "默认"]):
            if "强制搭售" not in keywords:
                keywords.append("强制搭售")

    # Remove generic "禁止用语" if more specific keywords are present
    if len(keywords) > 1 and "禁止用语" in keywords:
        keywords.remove("禁止用语")

    return keywords


def chinese_to_arabic(chinese_str: str) -> int:
    """Convert Chinese numeral string to Arabic number."""
    s = normalize_text(chinese_str)

    if not s:
        return 0

    single_digits = {"零": 0, "〇": 0, "一": 1, "二": 2, "三": 3, "四": 4,
                     "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}

    if s in single_digits:
        return single_digits[s]
    if s == "十":
        return 10
    if s == "百":
        return 100

    result = 0
    current = 0

    for char in s:
        if char in single_digits:
            current = single_digits[char]
        elif char == "十":
            if current == 0:
                current = 1
            result += current * 10
            current = 0
        elif char == "百":
            if current == 0:
                current = 1
            result += current * 100
            current = 0

    result += current
    return result


def find_articles_in_text(content: str, variant_numerals=False):
    """
    Find article boundaries in text. Articles must start at the beginning of a
    line (possibly with leading whitespace) and be followed by a title bracket,
    whitespace (including non-breaking space \\xa0), or newline.

    This distinguishes real article definitions from inline references like
    "违反本办法第八条规定" where the article number is followed by Chinese text.
    """
    if variant_numerals:
        numeral_chars = r"一二三四五六七八九十百千⼀⼆⼗⼋零〇"
    else:
        numeral_chars = r"一二三四五六七八九十百千零〇"

    # Match articles at line start (with optional leading whitespace)
    # Followed by: 【, [, regular space, non-breaking space, tab, or newline
    article_pattern = re.compile(
        rf"^[ \t]*(第[{numeral_chars}]+条)(?=[【\[\xa0 \t\n])",
        re.MULTILINE
    )

    return list(article_pattern.finditer(content))


def find_chapters_and_sections(content: str, variant_numerals=False):
    """Find chapter and section headings with their positions."""
    if variant_numerals:
        numeral_chars = r"一二三四五六七八九十百千⼀⼆⼗⼋零〇"
    else:
        numeral_chars = r"一二三四五六七八九十百千零〇"

    chapter_pattern = re.compile(
        rf"^[ \t]*(第[{numeral_chars}]+章)\s+(.+?)$",
        re.MULTILINE
    )
    section_pattern = re.compile(
        rf"^[ \t]*(第[{numeral_chars}]+节)\s+(.+?)$",
        re.MULTILINE
    )

    chapters = []
    for m in chapter_pattern.finditer(content):
        name = m.group(1) + " " + m.group(2).strip()
        chapters.append((m.start(), name))

    sections = []
    for m in section_pattern.finditer(content):
        name = m.group(1) + " " + m.group(2).strip()
        sections.append((m.start(), name))

    return chapters, sections


def get_chapter_at_pos(pos, chapters, sections=None):
    """Get the chapter (and optionally section) name at a given position."""
    current_chapter = ""
    current_chapter_pos = -1
    for ch_pos, ch_name in chapters:
        if ch_pos <= pos:
            current_chapter = ch_name
            current_chapter_pos = ch_pos
        else:
            break

    if sections:
        current_section = ""
        for sec_pos, sec_name in sections:
            if sec_pos <= pos and sec_pos >= current_chapter_pos:
                current_section = sec_name
            elif sec_pos > pos:
                break

        if current_section:
            return f"{current_chapter} {current_section}"

    return current_chapter


def parse_document(filepath: Path, doc_id: str, short_name: str,
                   variant_numerals=False) -> list:
    """
    Generic parser for regulatory documents.

    Handles:
    - Variant Unicode numerals (doc1: 保险销售行为管理办法)
    - Non-breaking spaces after article numbers (doc2: 互联网保险业务监管办法)
    - Bracketed titles 【title】 (doc3: 金融产品网络营销管理办法)
    """
    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    articles = []

    # Find chapters and sections
    chapters, sections = find_chapters_and_sections(content, variant_numerals)

    # Find article boundaries
    article_matches = find_articles_in_text(content, variant_numerals)

    # Numeral chars for cleanup regex
    numeral_chars = (r"一二三四五六七八九十百千⼀⼆⼗⼋零〇" if variant_numerals
                     else r"一二三四五六七八九十百千零〇")

    for i, match in enumerate(article_matches):
        article_number = match.group(1).strip()

        # Content starts after the article number
        start = match.end()
        if i + 1 < len(article_matches):
            end = article_matches[i + 1].start()
        else:
            end = len(content)

        article_content = content[start:end].strip()

        # Remove trailing chapter/section headers from content
        article_content = re.sub(
            rf"\n\s*第[{numeral_chars}]+章\s+.+$", "", article_content
        ).strip()
        article_content = re.sub(
            rf"\n\s*第[{numeral_chars}]+节\s+.+$", "", article_content
        ).strip()
        # Remove trailing PAGE markers (from doc3)
        article_content = re.sub(r"\n*\s*PAGE\s+.*$", "", article_content).strip()

        # Check for title in 【】brackets at the start
        title_match = re.match(r"[【\[](.+?)[】\]]\s*", article_content)
        title = ""
        if title_match:
            title = title_match.group(1)
            article_content = article_content[title_match.end():].strip()

        # Get chapter/section context
        chapter = get_chapter_at_pos(
            match.start(), chapters, sections if sections else None
        )

        # Convert article number to arabic for ID
        num_match = re.search(r"第(.+)条", article_number)
        num_str = num_match.group(1) if num_match else ""
        art_num = chinese_to_arabic(num_str)

        article_id = f"{doc_id}_art{art_num}"

        # Build full content string (includes article number and title)
        if title:
            full_content = f"{article_number}【{title}】{article_content}"
        else:
            full_content = f"{article_number} {article_content}"

        keywords = extract_keywords(article_content)

        articles.append({
            "id": article_id,
            "document": short_name,
            "chapter": normalize_text(chapter),
            "article_number": article_number,
            "title": title,
            "content": full_content,
            "keywords": keywords,
        })

    return articles


def main():
    all_articles = []

    # Parse document 1: 保险销售行为管理办法 (uses variant Unicode numerals)
    doc1_config = DOCUMENTS[0]
    filepath = DOCS_DIR / doc1_config["filename"]
    doc1_articles = parse_document(
        filepath, doc1_config["doc_id"], doc1_config["short_name"],
        variant_numerals=True
    )
    all_articles.extend(doc1_articles)

    # Parse document 2: 互联网保险业务监管办法 (standard Chinese, has sections)
    doc2_config = DOCUMENTS[1]
    filepath = DOCS_DIR / doc2_config["filename"]
    doc2_articles = parse_document(
        filepath, doc2_config["doc_id"], doc2_config["short_name"],
        variant_numerals=False
    )
    all_articles.extend(doc2_articles)

    # Parse document 3: 金融产品网络营销管理办法 (standard Chinese, has 【title】)
    doc3_config = DOCUMENTS[2]
    filepath = DOCS_DIR / doc3_config["filename"]
    doc3_articles = parse_document(
        filepath, doc3_config["doc_id"], doc3_config["short_name"],
        variant_numerals=False
    )
    all_articles.extend(doc3_articles)

    # Write output JSON
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(all_articles, f, ensure_ascii=False, indent=2)

    # Print summary
    print("=" * 60)
    print("Knowledge Base Build Summary")
    print("=" * 60)
    print(f"\nDocument 1: {doc1_config['short_name']}")
    print(f"  Articles extracted: {len(doc1_articles)}")
    if doc1_articles:
        print(f"  Range: {doc1_articles[0]['article_number']} - "
              f"{doc1_articles[-1]['article_number']}")

    print(f"\nDocument 2: {doc2_config['short_name']}")
    print(f"  Articles extracted: {len(doc2_articles)}")
    if doc2_articles:
        print(f"  Range: {doc2_articles[0]['article_number']} - "
              f"{doc2_articles[-1]['article_number']}")

    print(f"\nDocument 3: {doc3_config['short_name']}")
    print(f"  Articles extracted: {len(doc3_articles)}")
    if doc3_articles:
        print(f"  Range: {doc3_articles[0]['article_number']} - "
              f"{doc3_articles[-1]['article_number']}")

    print(f"\n{'=' * 60}")
    print(f"Total articles extracted: {len(all_articles)}")
    print(f"Output written to: {OUTPUT_PATH}")
    print(f"{'=' * 60}")

    # Print sample entries for verification
    print("\nSample entries (one per document):")
    for doc_articles, doc_name in [
        (doc1_articles, doc1_config["short_name"]),
        (doc2_articles, doc2_config["short_name"]),
        (doc3_articles, doc3_config["short_name"]),
    ]:
        if len(doc_articles) > 10:
            # Pick an article with keywords for a more interesting sample
            sample = next(
                (a for a in doc_articles if len(a["keywords"]) >= 3),
                doc_articles[0]
            )
        else:
            sample = doc_articles[0]
        print(f"\n  [{doc_name}] {sample['id']}:")
        print(f"    Chapter: {sample['chapter']}")
        print(f"    Article: {sample['article_number']}")
        print(f"    Title: {sample['title'] or '(none)'}")
        print(f"    Keywords: {sample['keywords']}")
        print(f"    Content preview: {sample['content'][:100]}...")


if __name__ == "__main__":
    main()
