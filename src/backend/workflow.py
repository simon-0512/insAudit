"""Main review workflow for insurance marketing content compliance."""
import json
import logging
from typing import Optional

import numpy as np

from .llm import chat_completion, vision_completion, get_embedding
from .models import ReviewResponse, ViolationItem
from .prompts import (
    IMAGE_EXTRACT_PROMPT,
    REVIEW_SYSTEM_PROMPT,
    REVIEW_USER_PROMPT_TEMPLATE,
    QUICK_CLASSIFY_PROMPT,
    QUERY_REWRITE_PROMPT,
    VIOLATION_KEYWORDS,
    WARNING_TYPES,
)
from .rag import search

logger = logging.getLogger(__name__)


def _format_regulations(regulations: list[dict]) -> str:
    if not regulations:
        return "未找到相关法规条款。"
    parts = []
    for i, reg in enumerate(regulations, 1):
        entry = (
            f"【法规{i}】\n"
            f"文件：{reg.get('document', '未知')}\n"
            f"条款：{reg.get('article', '未知')}\n"
            f"内容：{reg.get('content', '未知')}\n"
        )
        preconditions = reg.get('preconditions', '无')
        exceptions = reg.get('exceptions', '无')
        implicit_logic = reg.get('implicit_logic', '无')
        if preconditions != '无':
            entry += f"适用前提：{preconditions}\n"
        if exceptions != '无':
            entry += f"例外情况：{exceptions}\n"
        if implicit_logic != '无':
            entry += f"隐含逻辑：{implicit_logic}\n"
        parts.append(entry)
    return "\n".join(parts)


def _parse_llm_json(response_text: str) -> dict | None:
    text = response_text.strip()
    if text.startswith("```json"):
        text = text[7:]
    elif text.startswith("```"):
        text = text[3:]
    if text.endswith("```"):
        text = text[:-3]
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return None


def _cosine_similarity(a: list[float], b: list[float]) -> float:
    a_arr = np.array(a)
    b_arr = np.array(b)
    dot = np.dot(a_arr, b_arr)
    norm = np.linalg.norm(a_arr) * np.linalg.norm(b_arr)
    if norm == 0:
        return 0.0
    return float(dot / norm)


def _score_evidence_traceability(similarity: float) -> float:
    if similarity >= 0.85:
        return 1.0
    elif similarity >= 0.7:
        return 0.8
    elif similarity >= 0.5:
        return 0.5
    else:
        return 0.2


def _score_lexical_hit(content: str, violation_type: str) -> float:
    keywords = VIOLATION_KEYWORDS.get(violation_type, [])
    if not keywords:
        return 0.0
    for kw in keywords:
        if kw in content:
            return 1.0
    return 0.0


def _get_matched_keywords(content: str, violation_type: str) -> list[str]:
    keywords = VIOLATION_KEYWORDS.get(violation_type, [])
    return [kw for kw in keywords if kw in content]


def _compute_confidence(
    evidence_score: float,
    llm_score: float,
    stability_score: float,
    lexical_score: float,
    violation_type: str,
) -> float:
    confidence = (
        evidence_score * 0.3
        + llm_score * 0.25
        + stability_score * 0.25
        + lexical_score * 0.2
    )
    if violation_type in WARNING_TYPES:
        confidence = min(confidence, 0.75)
    return round(min(max(confidence, 0.0), 1.0), 2)


async def _get_quick_labels(content: str) -> set[str]:
    prompt = QUICK_CLASSIFY_PROMPT.format(content=content)
    messages = [{"role": "user", "content": prompt}]
    try:
        response = await chat_completion(messages)
        data = _parse_llm_json(response)
        if isinstance(data, list):
            return set(data)
    except Exception as e:
        logger.warning(f"Quick classify failed: {e}")
    return set()


async def _rewrite_query(content: str) -> dict | None:
    """Rewrite marketing content into regulatory language for better retrieval."""
    prompt = QUERY_REWRITE_PROMPT.format(content=content)
    messages = [{"role": "user", "content": prompt}]
    try:
        response = await chat_completion(messages)
        return _parse_llm_json(response)
    except Exception as e:
        logger.warning(f"Query rewrite failed: {e}")
        return None


async def _keyword_search_regulations(behaviors: list[str], subject_type: str) -> list[dict]:
    """Search regulations by matching prohibition_keywords from enriched data."""
    import json as _json
    import os
    from .config import REGULATIONS_JSON

    if not os.path.exists(REGULATIONS_JSON):
        return []

    with open(REGULATIONS_JSON, "r", encoding="utf-8") as f:
        all_regs = _json.load(f)

    matched = []
    search_terms = [b.lower() for b in behaviors]
    if subject_type:
        search_terms.append(subject_type.lower())

    for reg in all_regs:
        if not reg.get("is_prohibition"):
            continue
        keywords = reg.get("prohibition_keywords", [])
        content = reg.get("content", "").lower()
        # Check if any behavior term appears in the regulation's keywords or content
        for term in search_terms:
            if any(term in kw.lower() or kw.lower() in term for kw in keywords):
                matched.append({
                    "rule_id": reg.get("id", ""),
                    "document": reg.get("document", ""),
                    "article": reg.get("article_number", ""),
                    "content": reg.get("content", "")[:800],
                    "preconditions": reg.get("preconditions", "无"),
                    "exceptions": reg.get("exceptions", "无"),
                    "implicit_logic": reg.get("implicit_logic", "无"),
                    "is_prohibition": True,
                    "distance": 0.0,  # exact match
                })
                break
            if term in content:
                matched.append({
                    "rule_id": reg.get("id", ""),
                    "document": reg.get("document", ""),
                    "article": reg.get("article_number", ""),
                    "content": reg.get("content", "")[:800],
                    "preconditions": reg.get("preconditions", "无"),
                    "exceptions": reg.get("exceptions", "无"),
                    "implicit_logic": reg.get("implicit_logic", "无"),
                    "is_prohibition": True,
                    "distance": 0.1,  # content match
                })
                break

    return matched[:5]  # top 5 keyword matches


async def _verify_evidence(rule_content: str, regulations: list[dict]) -> tuple[float, float]:
    """Returns (score, raw_similarity)."""
    if not rule_content or not regulations:
        return 0.5, 0.0

    try:
        cited_embedding = await get_embedding(rule_content[:200])
    except Exception:
        return 0.5, 0.0

    best_similarity = 0.0
    for reg in regulations:
        actual_content = reg.get("content", "")
        if not actual_content:
            continue
        try:
            actual_embedding = await get_embedding(actual_content[:200])
            sim = _cosine_similarity(cited_embedding, actual_embedding)
            best_similarity = max(best_similarity, sim)
        except Exception:
            continue

    return _score_evidence_traceability(best_similarity), best_similarity


async def review_content(
    text: Optional[str] = None,
    image_base64: Optional[str] = None,
    debug: bool = False,
) -> ReviewResponse:
    """Run the full compliance review workflow with three-signal confidence scoring."""
    if not text and not image_base64:
        raise ValueError("Either text or image_base64 must be provided")

    debug_info = {} if debug else None

    # Step 1: Extract text from image if provided
    raw_content = text or ""
    if image_base64:
        logger.info("Extracting text from image...")
        extracted_text = await vision_completion(image_base64, IMAGE_EXTRACT_PROMPT)
        raw_content = f"{text}\n\n【图片提取内容】\n{extracted_text}" if text else extracted_text

    # Step 2: Query rewrite (semantic bridging)
    logger.info("Rewriting query for better retrieval...")
    rewrite_result = await _rewrite_query(raw_content)
    rewritten_query = None
    if rewrite_result:
        rewritten_query = rewrite_result.get("search_query", "")
        logger.info(f"Rewritten query: {rewritten_query}")
        logger.info(f"Subject: {rewrite_result.get('subject_type')}, Behaviors: {rewrite_result.get('behaviors')}")

    if debug and rewrite_result:
        debug_info["query_rewrite"] = rewrite_result

    # Step 3: Dual-path retrieval
    logger.info("Searching for relevant regulations (dual-path)...")

    # Path A: Vector search with rewritten query (or original if rewrite failed)
    search_text = rewritten_query if rewritten_query else raw_content
    vector_results = await search(search_text)

    # Path B: Keyword match against prohibition_keywords
    keyword_results = []
    if rewrite_result:
        behaviors = rewrite_result.get("behaviors", [])
        subject_type = rewrite_result.get("subject_type", "")
        keyword_results = await _keyword_search_regulations(behaviors, subject_type)

    # Merge and deduplicate (keyword results first as they are more precise)
    seen_ids = set()
    relevant_regulations = []
    for reg in keyword_results:
        rid = reg.get("rule_id", "")
        if rid not in seen_ids:
            seen_ids.add(rid)
            relevant_regulations.append(reg)
    for reg in vector_results:
        rid = reg.get("rule_id", "")
        if rid not in seen_ids:
            seen_ids.add(rid)
            relevant_regulations.append(reg)

    # Cap at top 12
    relevant_regulations = relevant_regulations[:12]
    logger.info(f"Found {len(relevant_regulations)} relevant regulations (vector={len(vector_results)}, keyword={len(keyword_results)})")

    if debug:
        debug_info["rag_results"] = [
            {"article": r["article"], "document": r["document"], "distance": r.get("distance"), "preconditions": r.get("preconditions", "无"), "exceptions": r.get("exceptions", "无"), "source": "keyword" if r.get("distance", 1) <= 0.1 else "vector"}
            for r in relevant_regulations
        ]

    # Step 4: Main review (first pass - full reasoning)
    regulations_text = _format_regulations(relevant_regulations)
    user_prompt = REVIEW_USER_PROMPT_TEMPLATE.format(
        content=raw_content,
        regulations=regulations_text,
    )
    messages = [
        {"role": "system", "content": REVIEW_SYSTEM_PROMPT},
        {"role": "user", "content": user_prompt},
    ]
    logger.info("Calling LLM for compliance review (pass 1)...")
    response_text = await chat_completion(messages)

    if debug:
        debug_info["prompt_system"] = REVIEW_SYSTEM_PROMPT
        debug_info["prompt_user"] = user_prompt
        debug_info["llm_response_raw"] = response_text

    # Step 5: Quick classification (second pass - labels only)
    logger.info("Calling LLM for quick classification (pass 2)...")
    quick_classify_prompt = QUICK_CLASSIFY_PROMPT.format(content=raw_content)
    quick_labels = await _get_quick_labels(raw_content)
    logger.info(f"Quick labels: {quick_labels}")

    if debug:
        debug_info["quick_classify_prompt"] = quick_classify_prompt
        debug_info["quick_classify_labels"] = list(quick_labels)

    # Step 6: Parse first-pass response
    data = _parse_llm_json(response_text)
    if not data:
        return ReviewResponse(
            compliant=False, violations=[], summary="审查结果解析失败",
            raw_content=raw_content, debug_info=debug_info,
        )

    # Step 7: Compute three-signal confidence for each violation
    violations = []
    confidence_traces = []

    for v in data.get("violations", []):
        violation_type = v.get("violation_type", "其他")
        rule_content = v.get("rule_content", "")

        # Signal 1: Evidence traceability
        evidence_score, raw_similarity = await _verify_evidence(rule_content, relevant_regulations)

        # Signal 2: LLM self-assessment
        llm_score = float(v.get("confidence", 0.5))
        llm_score = min(max(llm_score, 0.0), 1.0)

        # Signal 3: Judgment stability
        stability_score = 1.0 if violation_type in quick_labels else 0.5

        # Signal 4: Lexical hit
        lexical_score = _score_lexical_hit(raw_content, violation_type)
        matched_keywords = _get_matched_keywords(raw_content, violation_type)

        # Compute final confidence
        confidence = _compute_confidence(
            evidence_score, llm_score, stability_score, lexical_score, violation_type
        )

        # Build confidence detail
        confidence_detail = {
            "evidence_traceability": {"score": evidence_score, "weight": 0.3, "weighted": round(evidence_score * 0.3, 3), "raw_similarity": round(raw_similarity, 4)},
            "llm_self_assessment": {"score": llm_score, "weight": 0.25, "weighted": round(llm_score * 0.25, 3)},
            "judgment_stability": {"score": stability_score, "weight": 0.25, "weighted": round(stability_score * 0.25, 3), "in_quick_labels": violation_type in quick_labels},
            "lexical_hit": {"score": lexical_score, "weight": 0.2, "weighted": round(lexical_score * 0.2, 3), "matched_keywords": matched_keywords},
            "raw_total": round(evidence_score * 0.3 + llm_score * 0.25 + stability_score * 0.25 + lexical_score * 0.2, 3),
            "capped": violation_type in WARNING_TYPES,
        }

        if debug:
            confidence_traces.append({
                "violation_type": violation_type,
                "confidence_detail": confidence_detail,
                "final_confidence": confidence,
                "filtered_out": confidence < 0.3,
            })

        # Filter low confidence
        if confidence < 0.3:
            continue

        severity = "warning" if violation_type in WARNING_TYPES else "violation"

        violations.append(ViolationItem(
            violation_type=violation_type,
            severity=severity,
            rule_id=v.get("rule_id", ""),
            rule_document=v.get("rule_document", ""),
            rule_article=v.get("rule_article", ""),
            rule_content=rule_content,
            confidence=confidence,
            confidence_detail=confidence_detail,
            explanation=v.get("explanation", ""),
        ))

    violations.sort(key=lambda x: x.confidence, reverse=True)

    if debug:
        debug_info["confidence_traces"] = confidence_traces

    return ReviewResponse(
        compliant=data.get("compliant", len(violations) == 0),
        violations=violations,
        summary=data.get("summary", "审查完成"),
        raw_content=raw_content,
        debug_info=debug_info,
    )
