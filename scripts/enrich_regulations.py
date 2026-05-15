"""
条文关联预处理脚本：调用百炼 API 为每条法规标注前置条件、关联条文、例外情况。
输出结果存入 data/regulations_enriched.json
"""
import json
import os
import sys
import time
from openai import OpenAI

# Config
API_KEY = "sk-9bc02c3e17144b76b7be4c9cf4798aaf"
BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
MODEL = "qwen-plus"

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INPUT_PATH = os.path.join(BASE_DIR, "data", "regulations.json")
OUTPUT_PATH = os.path.join(BASE_DIR, "data", "regulations_enriched.json")

client = OpenAI(api_key=API_KEY, base_url=BASE_URL)

ENRICH_PROMPT = """你是一位法规分析专家。请分析以下保险监管法规条款，提取其中的隐含逻辑和上下文依赖关系。

【条款信息】
文件：{document}
章节：{chapter}
条款号：{article_number}
内容：{content}

请以JSON格式输出以下字段：

{{
  "preconditions": "该条款生效的前置条件（如适用的主体类型、产品类型、渠道类型等）。如果无特殊前置条件，填'无'",
  "related_articles": "该条款引用或依赖的其他条款编号列表（如'第八条'、'第十四条'等），仅列出本条文中明确提及的。如果没有，填空数组[]",
  "exceptions": "该条款的例外情况或排除条件。如果没有，填'无'",
  "implicit_logic": "该条款中隐含的判断逻辑（如需要先判断产品类型才能确定是否适用）。如果逻辑直白无隐含，填'无'",
  "is_prohibition": true/false,
  "prohibition_keywords": "如果是禁止性条款，提取核心禁止行为的关键词列表（如['承诺收益','保本']）。非禁止性条款填[]"
}}

只输出JSON，不要其他文字。"""


def enrich_article(article: dict) -> dict:
    """Call LLM to enrich a single article with relationship metadata."""
    prompt = ENRICH_PROMPT.format(
        document=article["document"],
        chapter=article["chapter"],
        article_number=article["article_number"],
        content=article["content"],
    )

    try:
        response = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        text = response.choices[0].message.content.strip()
        # Parse JSON
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        text = text.strip()
        enrichment = json.loads(text)
        return enrichment
    except json.JSONDecodeError as e:
        print(f"  JSON parse error: {e}")
        return None
    except Exception as e:
        print(f"  API error: {e}")
        return None


def main():
    # Load regulations
    with open(INPUT_PATH, "r", encoding="utf-8") as f:
        regulations = json.load(f)

    print(f"Loaded {len(regulations)} articles from {INPUT_PATH}")
    print(f"Output will be saved to {OUTPUT_PATH}")
    print(f"Model: {MODEL}")
    print("=" * 60)

    enriched = []
    errors = 0

    for i, article in enumerate(regulations):
        article_id = article["id"]
        article_num = article["article_number"]
        doc_name = article["document"]

        print(f"[{i+1}/{len(regulations)}] {doc_name} {article_num} ({article_id})...", end=" ")
        sys.stdout.flush()

        result = enrich_article(article)

        if result:
            enriched_article = {**article, **result}
            enriched.append(enriched_article)
            # Show key info
            is_prohibition = result.get("is_prohibition", False)
            keywords = result.get("prohibition_keywords", [])
            related = result.get("related_articles", [])
            status = "禁止性" if is_prohibition else "一般性"
            print(f"{status} | 关联:{related} | 关键词:{keywords[:3]}")
        else:
            # Keep original without enrichment
            enriched_article = {**article, "enrich_error": True}
            enriched.append(enriched_article)
            errors += 1
            print("ERROR")

        # Rate limiting - avoid hitting API too fast
        time.sleep(0.3)

        # Save intermediate results every 20 articles
        if (i + 1) % 20 == 0:
            with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
                json.dump(enriched, f, ensure_ascii=False, indent=2)
            print(f"  [checkpoint saved: {i+1} articles]")

    # Final save
    with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(enriched, f, ensure_ascii=False, indent=2)

    # Summary
    print("\n" + "=" * 60)
    print(f"Done! {len(enriched)} articles processed, {errors} errors")
    print(f"Output: {OUTPUT_PATH}")

    # Stats
    prohibitions = sum(1 for a in enriched if a.get("is_prohibition"))
    with_related = sum(1 for a in enriched if a.get("related_articles") and len(a.get("related_articles", [])) > 0)
    with_preconditions = sum(1 for a in enriched if a.get("preconditions", "无") != "无")
    with_exceptions = sum(1 for a in enriched if a.get("exceptions", "无") != "无")

    print(f"\nStats:")
    print(f"  禁止性条款: {prohibitions}/{len(enriched)}")
    print(f"  有关联条文: {with_related}/{len(enriched)}")
    print(f"  有前置条件: {with_preconditions}/{len(enriched)}")
    print(f"  有例外情况: {with_exceptions}/{len(enriched)}")


if __name__ == "__main__":
    main()
