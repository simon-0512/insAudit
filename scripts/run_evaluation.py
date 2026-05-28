#!/usr/bin/env python3
"""
Evaluation script for the review API.

Reads test cases from data/test_cases.json, calls the review API for each case,
compares responses with expected results, and produces metrics and a detailed report.
"""

import asyncio
import json
import time
from pathlib import Path
from collections import defaultdict

import aiohttp

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
TEST_CASES_PATH = BASE_DIR / "data" / "test_cases_full.json"
REPORT_OUTPUT_PATH = BASE_DIR / "data" / "evaluation_report_full.json"

# API configuration
API_URL = "http://localhost:8000/api/review"
MAX_CONCURRENCY = 1
MAX_RETRIES = 3
RETRY_DELAY = 15  # seconds between retries


async def run_single_test(session, test_case, semaphore):
    """Run a single test case against the review API with retry logic.

    Args:
        session: aiohttp ClientSession
        test_case: dict with 'input' and 'expected' keys
        semaphore: asyncio.Semaphore to limit concurrency

    Returns:
        dict with test_case id, expected, actual response, timing, and error info
    """
    test_id = test_case.get("id", "unknown")
    result = {
        "id": test_id,
        "expected": {
            "compliant": test_case.get("expected_compliant", True),
            "violations": test_case.get("expected_violation_types", []),
        },
        "actual": None,
        "error": None,
        "duration_seconds": 0.0,
    }

    async with semaphore:
        for attempt in range(MAX_RETRIES):
            start = time.perf_counter()
            try:
                payload = {"text": test_case.get("content", "")}
                async with session.post(API_URL, json=payload, timeout=aiohttp.ClientTimeout(total=120)) as resp:
                    elapsed = time.perf_counter() - start
                    result["duration_seconds"] = round(elapsed, 4)

                    if resp.status == 200:
                        result["actual"] = await resp.json()
                        result["error"] = None
                        print(f"  [{test_id}] OK ({elapsed:.1f}s)")
                        return result
                    else:
                        body = await resp.text()
                        result["error"] = f"HTTP {resp.status}: {body[:200]}"
                        if resp.status == 500 and "rate limit" in body.lower():
                            if attempt < MAX_RETRIES - 1:
                                wait = RETRY_DELAY * (attempt + 1)
                                print(f"  [{test_id}] Rate limited, retry {attempt+1}/{MAX_RETRIES} in {wait}s...")
                                await asyncio.sleep(wait)
                                continue
            except asyncio.TimeoutError:
                elapsed = time.perf_counter() - start
                result["duration_seconds"] = round(elapsed, 4)
                result["error"] = "Request timed out (120s)"
            except aiohttp.ClientError as e:
                elapsed = time.perf_counter() - start
                result["duration_seconds"] = round(elapsed, 4)
                result["error"] = f"Connection error: {str(e)}"
            except Exception as e:
                elapsed = time.perf_counter() - start
                result["duration_seconds"] = round(elapsed, 4)
                result["error"] = f"Unexpected error: {str(e)}"

            if attempt < MAX_RETRIES - 1:
                await asyncio.sleep(RETRY_DELAY)
            else:
                print(f"  [{test_id}] FAILED after {MAX_RETRIES} attempts")

    return result


async def run_evaluation():
    """Main evaluation loop: load test cases, call API, compute metrics, save report."""
    # Load test cases
    if not TEST_CASES_PATH.exists():
        print(f"ERROR: Test cases file not found at {TEST_CASES_PATH}")
        return

    with open(TEST_CASES_PATH, "r", encoding="utf-8") as f:
        test_cases = json.load(f)

    print(f"Loaded {len(test_cases)} test cases from {TEST_CASES_PATH}")
    print(f"API endpoint: {API_URL}")
    print(f"Max concurrency: {MAX_CONCURRENCY}")
    print("-" * 60)

    semaphore = asyncio.Semaphore(MAX_CONCURRENCY)
    results = []

    total_start = time.perf_counter()

    async with aiohttp.ClientSession() as session:
        tasks = [
            run_single_test(session, tc, semaphore)
            for tc in test_cases
        ]
        results = await asyncio.gather(*tasks)

    total_elapsed = time.perf_counter() - total_start

    # Convert to list (gather returns a list already, but be explicit)
    results = list(results)

    # Calculate metrics
    metrics = calculate_metrics(results)
    metrics["timing"] = {
        "total_seconds": round(total_elapsed, 3),
        "avg_per_case_seconds": round(total_elapsed / max(len(results), 1), 3),
        "total_cases": len(results),
        "successful_calls": sum(1 for r in results if r["error"] is None),
        "failed_calls": sum(1 for r in results if r["error"] is not None),
    }

    # Print formatted report
    print_report(metrics, results)

    # Build report in frontend-compatible format
    failed_cases = []
    for r in results:
        if r["error"] is None and r["actual"] is not None:
            expected_compliant = r["expected"].get("compliant", True)
            actual_compliant = r["actual"].get("compliant", True)
            if expected_compliant != actual_compliant:
                # Extract actual violation types
                raw_violations = r["actual"].get("violations", [])
                actual_types = []
                for v in raw_violations:
                    if isinstance(v, dict):
                        actual_types.append(v.get("violation_type", v.get("type", str(v))))
                    else:
                        actual_types.append(str(v))
                failed_cases.append({
                    "id": r["id"],
                    "expected": "违规" if not expected_compliant else "合规",
                    "actual": "违规" if not actual_compliant else "合规",
                    "actual_types": actual_types,
                })

    total_valid = sum(1 for r in results if r["error"] is None and r["actual"] is not None)
    passed = total_valid - len(failed_cases)

    report = {
        "total": total_valid,
        "passed": passed,
        "accuracy": metrics["accuracy"],
        "failed": failed_cases,
        "metrics": metrics,
    }

    REPORT_OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(REPORT_OUTPUT_PATH, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False, default=str)

    print(f"\nDetailed report saved to: {REPORT_OUTPUT_PATH}")


def calculate_metrics(results):
    """Calculate evaluation metrics from results.

    Expected format for each result:
        result["expected"] = {
            "compliant": bool,
            "violations": ["violation_type_1", ...]
        }
        result["actual"] = {
            "compliant": bool,
            "violations": [{"type": "violation_type_1", ...}, ...] or ["violation_type_1", ...]
        }

    Returns:
        dict with accuracy, precision, recall, f1, per-violation rates, confusion matrix
    """
    # Filter to only results with successful API calls
    valid_results = [r for r in results if r["error"] is None and r["actual"] is not None]

    if not valid_results:
        return {
            "accuracy": 0.0,
            "precision": 0.0,
            "recall": 0.0,
            "f1": 0.0,
            "confusion_matrix": {"TP": 0, "FP": 0, "TN": 0, "FN": 0},
            "per_violation_type": {},
            "total_evaluated": 0,
        }

    # Compliance-level confusion matrix
    # Positive = non-compliant (has violations), Negative = compliant (no violations)
    tp = 0  # predicted non-compliant, actually non-compliant
    fp = 0  # predicted non-compliant, actually compliant
    tn = 0  # predicted compliant, actually compliant
    fn = 0  # predicted compliant, actually non-compliant

    # Per-violation-type tracking
    violation_type_stats = defaultdict(lambda: {"tp": 0, "fp": 0, "fn": 0, "total_expected": 0})

    for r in valid_results:
        expected = r["expected"]
        actual = r["actual"]

        expected_compliant = expected.get("compliant", True)
        actual_compliant = actual.get("compliant", True)

        # Compliance-level metrics
        if not actual_compliant and not expected_compliant:
            tp += 1
        elif not actual_compliant and expected_compliant:
            fp += 1
        elif actual_compliant and expected_compliant:
            tn += 1
        elif actual_compliant and not expected_compliant:
            fn += 1

        # Per-violation-type metrics
        expected_violations = set(expected.get("violations", []))
        # Handle violations that might be dicts with a "violation_type" key or plain strings
        raw_actual_violations = actual.get("violations", [])
        actual_violations = set()
        for v in raw_actual_violations:
            if isinstance(v, dict):
                actual_violations.add(v.get("violation_type", v.get("type", str(v))))
            else:
                actual_violations.add(str(v))

        # Track per-type
        all_types = expected_violations | actual_violations
        for vtype in expected_violations:
            violation_type_stats[vtype]["total_expected"] += 1
            if vtype in actual_violations:
                violation_type_stats[vtype]["tp"] += 1
            else:
                violation_type_stats[vtype]["fn"] += 1

        for vtype in actual_violations:
            if vtype not in expected_violations:
                violation_type_stats[vtype]["fp"] += 1

    # Calculate overall metrics
    total = tp + fp + tn + fn
    accuracy = (tp + tn) / total if total > 0 else 0.0
    precision = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    recall = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = (2 * precision * recall) / (precision + recall) if (precision + recall) > 0 else 0.0

    # Per-violation detection rates
    per_violation = {}
    for vtype, stats in violation_type_stats.items():
        vtp = stats["tp"]
        vfp = stats["fp"]
        vfn = stats["fn"]
        v_precision = vtp / (vtp + vfp) if (vtp + vfp) > 0 else 0.0
        v_recall = vtp / (vtp + vfn) if (vtp + vfn) > 0 else 0.0
        v_f1 = (2 * v_precision * v_recall) / (v_precision + v_recall) if (v_precision + v_recall) > 0 else 0.0
        per_violation[vtype] = {
            "precision": round(v_precision, 4),
            "recall": round(v_recall, 4),
            "f1": round(v_f1, 4),
            "true_positives": vtp,
            "false_positives": vfp,
            "false_negatives": vfn,
            "total_expected": stats["total_expected"],
        }

    return {
        "accuracy": round(accuracy, 4),
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "confusion_matrix": {"TP": tp, "FP": fp, "TN": tn, "FN": fn},
        "per_violation_type": per_violation,
        "total_evaluated": len(valid_results),
    }


def print_report(metrics, results):
    """Print a formatted summary table to stdout."""
    print("\n" + "=" * 60)
    print("  EVALUATION REPORT")
    print("=" * 60)

    # Timing
    timing = metrics.get("timing", {})
    print(f"\n  Timing")
    print(f"  {'Total time:':<25} {timing.get('total_seconds', 0):.3f}s")
    print(f"  {'Avg per case:':<25} {timing.get('avg_per_case_seconds', 0):.3f}s")
    print(f"  {'Total cases:':<25} {timing.get('total_cases', 0)}")
    print(f"  {'Successful calls:':<25} {timing.get('successful_calls', 0)}")
    print(f"  {'Failed calls:':<25} {timing.get('failed_calls', 0)}")

    # Overall metrics
    print(f"\n  Overall Metrics")
    print(f"  {'-' * 40}")
    print(f"  {'Accuracy:':<25} {metrics['accuracy']:.4f}")
    print(f"  {'Precision:':<25} {metrics['precision']:.4f}")
    print(f"  {'Recall:':<25} {metrics['recall']:.4f}")
    print(f"  {'F1 Score:':<25} {metrics['f1']:.4f}")
    print(f"  {'Total evaluated:':<25} {metrics['total_evaluated']}")

    # Confusion matrix
    cm = metrics["confusion_matrix"]
    print(f"\n  Confusion Matrix (Violation Detection)")
    print(f"  {'-' * 40}")
    print(f"  {'':>20} {'Predicted':>10} {'Predicted':>10}")
    print(f"  {'':>20} {'Positive':>10} {'Negative':>10}")
    print(f"  {'Actual Positive:':<20} {'TP=' + str(cm['TP']):>10} {'FN=' + str(cm['FN']):>10}")
    print(f"  {'Actual Negative:':<20} {'FP=' + str(cm['FP']):>10} {'TN=' + str(cm['TN']):>10}")

    # Per-violation-type table
    per_viol = metrics.get("per_violation_type", {})
    if per_viol:
        print(f"\n  Per-Violation-Type Detection Rates")
        print(f"  {'-' * 56}")
        header = f"  {'Type':<20} {'Prec':>7} {'Recall':>7} {'F1':>7} {'TP':>4} {'FP':>4} {'FN':>4}"
        print(header)
        print(f"  {'-' * 56}")
        for vtype, stats in sorted(per_viol.items()):
            row = (
                f"  {vtype:<20} "
                f"{stats['precision']:>7.4f} "
                f"{stats['recall']:>7.4f} "
                f"{stats['f1']:>7.4f} "
                f"{stats['true_positives']:>4} "
                f"{stats['false_positives']:>4} "
                f"{stats['false_negatives']:>4}"
            )
            print(row)

    # Errors summary
    errors = [r for r in results if r["error"] is not None]
    if errors:
        print(f"\n  Errors ({len(errors)} cases)")
        print(f"  {'-' * 40}")
        for err_result in errors[:10]:  # Show first 10
            print(f"  [{err_result['id']}] {err_result['error'][:80]}")
        if len(errors) > 10:
            print(f"  ... and {len(errors) - 10} more errors")

    print("\n" + "=" * 60)


if __name__ == "__main__":
    asyncio.run(run_evaluation())
