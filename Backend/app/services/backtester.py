"""
EDMOND Backtester — 97주 예산 최적화 역사적 시뮬레이션
======================================================

각 주차에 대해 ML 예측 기반 예산 최적화를 적용했을 때
실제 집행 결과 대비 기대 개선 효과를 계산합니다.

방법론:
  - week_states의 캠페인 데이터에는 이미 predictedROI / predictedROAS 포함
  - 최적화 알고리즘은 예측 ROI/ROAS 기준으로 고수익 캠페인에 예산 집중
  - 기대 수익 = Σ(추천 예산 × 예측 ROAS) — 동일 총예산 내 재배분만
  - Walk-forward: 각 주차 독립 처리, 미래 정보 미사용
"""
from __future__ import annotations

import copy
import statistics
from typing import Dict, List, Optional

from app.services import optimizer as optimizer_service


def _run_single_week(week: str, campaigns: List[Dict], summary: Dict) -> Optional[Dict]:
    """단일 주차 백테스트 실행.

    데이터에 이미 포함된 predictedROI / predictedROAS를 활용하여
    최적 예산 배분 시 기대 수익을 계산하고 실제와 비교합니다.
    """
    if not campaigns:
        return None

    # 실제 집행 총액
    actual_spends = [c.get("actualSpend", c.get("spend", 0)) for c in campaigns]
    total_actual_spend = sum(actual_spends)
    if total_actual_spend <= 0:
        return None

    min_spend = min((s for s in actual_spends if s > 0), default=0)

    # ── 예측 기반 최적화 ──────────────────────────────────────────────────────
    # week_states 캠페인에는 predictedROI / predictedROAS가 이미 포함됨
    # 복사본에서 roi/roas를 예측값으로 오버라이드 → 옵티마이저가 예측 기준 배분
    enriched = copy.deepcopy(campaigns)
    for c in enriched:
        pred_roi = c.get("predictedROI", c.get("roi", 0))
        pred_roas = c.get("predictedROAS", c.get("roas", 1.0))
        c["roi"] = max(pred_roi, 0)
        c["roas"] = max(pred_roas, 0)

    constraints = {
        "minSpendPerCampaign": max(min_spend * 0.2, 0),
        "maxTotalBudget": total_actual_spend,   # 동일 총예산 유지
        "segmentLocks": [],
        "geoRequirements": [],
        "ctrThreshold": 0.0,
        "channelLimits": [],
    }

    try:
        opt_campaigns, total_metrics, _ = optimizer_service.run_optimization(
            enriched, constraints
        )
    except Exception:
        opt_campaigns = enriched
        total_metrics = {}

    # ── 실제 성과 ─────────────────────────────────────────────────────────────
    actual_value = sum(
        c.get("actualConversionValue", c.get("conversionValue", 0)) for c in campaigns
    )
    actual_roi = (
        (actual_value - total_actual_spend) / total_actual_spend
        if total_actual_spend > 0
        else 0
    )
    actual_roas = actual_value / total_actual_spend if total_actual_spend > 0 else 0

    # ── 최적화 기대 성과 ───────────────────────────────────────────────────────
    # enriched 캠페인의 roas = predictedROAS (위에서 오버라이드됨)
    # opt_campaigns는 enriched를 기반으로 recommendedSpend가 추가된 것
    # 기대 수익 = Σ(추천 예산 × 예측 ROAS)
    opt_spend = sum(c.get("recommendedSpend", c.get("spend", 0)) for c in opt_campaigns)
    opt_expected_value = sum(
        c.get("recommendedSpend", c.get("spend", 0))
        * max(c.get("roas", 1.0), 0)   # roas = predictedROAS (오버라이드됨)
        for c in opt_campaigns
    )
    opt_expected_roi = (
        (opt_expected_value - opt_spend) / opt_spend if opt_spend > 0 else 0
    )
    opt_expected_roas = opt_expected_value / opt_spend if opt_spend > 0 else 0

    # ── 개선 지표 ─────────────────────────────────────────────────────────────
    revenue_delta = opt_expected_value - actual_value
    revenue_delta_pct = (
        (revenue_delta / actual_value * 100) if actual_value > 0 else 0
    )
    roi_delta = opt_expected_roi - actual_roi
    roas_delta = opt_expected_roas - actual_roas

    return {
        "week": week,
        "campaignCount": len(campaigns),
        "actualSpend": round(total_actual_spend, 2),
        "actualRevenue": round(actual_value, 2),
        "actualROI": round(actual_roi, 4),
        "actualROAS": round(actual_roas, 4),
        "optimizedSpend": round(opt_spend, 2),
        "expectedRevenue": round(opt_expected_value, 2),
        "expectedROI": round(opt_expected_roi, 4),
        "expectedROAS": round(opt_expected_roas, 4),
        "revenueDeltaAbs": round(revenue_delta, 2),
        "revenueDeltaPct": round(revenue_delta_pct, 2),
        "roiDelta": round(roi_delta, 4),
        "roasDelta": round(roas_delta, 4),
        "improved": revenue_delta_pct > 0,
        "optimizerROI": round(total_metrics.get("optimizedAvgROI", opt_expected_roi), 4),
        "optimizerImprovePct": round(
            total_metrics.get("improvementPercent", revenue_delta_pct), 2
        ),
    }


def run_full_backtest(week_states: Dict[str, Dict]) -> Dict:
    """97주 전체 백테스트 실행 및 통계 계산."""
    results: List[Dict] = []
    weeks_sorted = sorted(week_states.keys())
    total = len(weeks_sorted)

    for i, week in enumerate(weeks_sorted, 1):
        state = week_states[week]
        raw_campaigns = state.get("campaigns", [])
        summary = state.get("summary", {})

        # Pydantic 모델 → dict 변환
        campaigns: List[Dict] = []
        for c in raw_campaigns:
            if hasattr(c, "model_dump"):
                campaigns.append(c.model_dump())
            elif isinstance(c, dict):
                campaigns.append(c)

        summary_dict: Dict
        if isinstance(summary, dict):
            summary_dict = summary
        elif hasattr(summary, "model_dump"):
            summary_dict = summary.model_dump()
        else:
            summary_dict = {}

        result = _run_single_week(week, campaigns, summary_dict)
        if result:
            results.append(result)
            sign = "+" if result["revenueDeltaPct"] >= 0 else ""
            print(
                f"  [{i:3d}/{total}] {week}: "
                f"${result['actualRevenue']:>12,.0f} → "
                f"${result['expectedRevenue']:>12,.0f} "
                f"({sign}{result['revenueDeltaPct']:.1f}%)"
            )

    if not results:
        return {"weeks": [], "summary": {}}

    improvements = [r["revenueDeltaPct"] for r in results]
    roi_improvements = [r["roiDelta"] for r in results]
    positive = [r for r in results if r["improved"]]
    avg_actual_roas = statistics.mean(r["actualROAS"] for r in results)
    avg_opt_roas = statistics.mean(r["expectedROAS"] for r in results)

    return {
        "weeks": results,
        "summary": {
            "totalWeeks": len(results),
            "avgRevenueDeltaPct": round(statistics.mean(improvements), 2),
            "medianRevenueDeltaPct": round(statistics.median(improvements), 2),
            "totalActualRevenue": round(sum(r["actualRevenue"] for r in results), 2),
            "totalExpectedRevenue": round(sum(r["expectedRevenue"] for r in results), 2),
            "totalRevenueDelta": round(
                sum(r["expectedRevenue"] - r["actualRevenue"] for r in results), 2
            ),
            "weeksImproved": len(positive),
            "weeksImprovedPct": round(len(positive) / len(results) * 100, 1),
            "bestWeek": max(results, key=lambda r: r["revenueDeltaPct"])["week"],
            "bestWeekImprovement": round(max(improvements), 2),
            "worstWeek": min(results, key=lambda r: r["revenueDeltaPct"])["week"],
            "worstWeekImprovement": round(min(improvements), 2),
            "avgActualROI": round(statistics.mean(r["actualROI"] for r in results), 4),
            "avgOptimizedROI": round(statistics.mean(r["expectedROI"] for r in results), 4),
            "avgROIImprovement": round(statistics.mean(roi_improvements), 4),
            "avgActualROAS": round(avg_actual_roas, 4),
            "avgOptimizedROAS": round(avg_opt_roas, 4),
            "roasDeltaPct": round(
                (avg_opt_roas - avg_actual_roas) / avg_actual_roas * 100
                if avg_actual_roas
                else 0,
                2,
            ),
        },
    }



def _run_single_week(week: str, campaigns: List[Dict], summary: Dict) -> Optional[Dict]:
    """단일 주차 백테스트 실행.

    Args:
        week: 주차 식별자 (예: "2024-W15")
        campaigns: 해당 주차 캠페인 데이터 리스트
        summary: 주차 요약 (총 집행액 등)

    Returns:
        백테스트 결과 딕셔너리 또는 데이터 부족 시 None
    """
    if not campaigns:
        return None

    # 실제 집행 총액 (동일 예산 제약 — 추가 예산 없이 재배분만)
    actual_spends = [c.get("actualSpend", c.get("spend", 0)) for c in campaigns]
    total_actual_spend = sum(actual_spends)
    if total_actual_spend <= 0:
        return None

    min_spend = min((s for s in actual_spends if s > 0), default=0)

    constraints = {
        "minSpendPerCampaign": max(min_spend * 0.2, 0),
        "maxTotalBudget": total_actual_spend,
        "segmentLocks": [],
        "geoRequirements": [],
        "ctrThreshold": 0.0,
        "channelLimits": [],
    }

    # ML 예측 실행 — predictedROI / predictedROAS / confidenceScore 추가
    try:
        predicted_campaigns, ml_meta = ml_service.generate_predictions(campaigns)
    except Exception:
        predicted_campaigns = campaigns
        ml_meta = {}

    # 예산 최적화 실행 — recommendedSpend 업데이트
    try:
        opt_campaigns, total_metrics, constraint_notes = optimizer_service.run_optimization(
            predicted_campaigns, constraints
        )
    except Exception:
        opt_campaigns = predicted_campaigns
        total_metrics = {}
        constraint_notes = []

    # ── 실제 성과 메트릭 ──────────────────────────────────
    actual_value = sum(
        c.get("actualConversionValue", c.get("conversionValue", 0)) for c in campaigns
    )
    actual_roi = (
        (actual_value - total_actual_spend) / total_actual_spend
        if total_actual_spend > 0
        else 0
    )
    actual_roas = actual_value / total_actual_spend if total_actual_spend > 0 else 0

    # ── 최적화 기대 성과 메트릭 ────────────────────────────
    # 기대 전환 가치 = 추천 예산 × predictedROAS
    # predictedROAS = 예측 ROAS (전환가치/지출) — ML이 추정
    opt_expected_value = sum(
        c.get("recommendedSpend", c.get("spend", 0))
        * max(c.get("predictedROAS", c.get("roas", 1.0)), 0)
        for c in opt_campaigns
    )
    opt_spend = sum(c.get("recommendedSpend", c.get("spend", 0)) for c in opt_campaigns)
    opt_expected_roi = (
        (opt_expected_value - opt_spend) / opt_spend if opt_spend > 0 else 0
    )
    opt_expected_roas = opt_expected_value / opt_spend if opt_spend > 0 else 0

    # ── 개선 지표 ─────────────────────────────────────────
    revenue_delta = opt_expected_value - actual_value
    revenue_delta_pct = (
        (revenue_delta / actual_value * 100) if actual_value > 0 else 0
    )
    roi_delta = opt_expected_roi - actual_roi
    roas_delta = opt_expected_roas - actual_roas

    return {
        "week": week,
        "campaignCount": len(campaigns),
        # 실제 집행 결과
        "actualSpend": round(total_actual_spend, 2),
        "actualRevenue": round(actual_value, 2),
        "actualROI": round(actual_roi, 4),
        "actualROAS": round(actual_roas, 4),
        # 최적화 기대 결과
        "optimizedSpend": round(opt_spend, 2),
        "expectedRevenue": round(opt_expected_value, 2),
        "expectedROI": round(opt_expected_roi, 4),
        "expectedROAS": round(opt_expected_roas, 4),
        # 개선 지표
        "revenueDeltaAbs": round(revenue_delta, 2),
        "revenueDeltaPct": round(revenue_delta_pct, 2),
        "roiDelta": round(roi_delta, 4),
        "roasDelta": round(roas_delta, 4),
        "improved": revenue_delta_pct > 0,
        # 옵티마이저 내부 메트릭
        "optimizerROI": round(total_metrics.get("optimizedAvgROI", opt_expected_roi), 4),
        "optimizerImprovePct": round(
            total_metrics.get("improvementPercent", revenue_delta_pct), 2
        ),
    }


def run_full_backtest(week_states: Dict[str, Dict]) -> Dict:
    """97주 전체 백테스트 실행 및 통계 계산.

    Args:
        week_states: DataRepository.week_states 전체 (week → state dict)

    Returns:
        {
            "weeks": List[Dict],   # 주차별 상세 결과
            "summary": Dict,       # 전체 통계
        }
    """
    results: List[Dict] = []
    weeks_sorted = sorted(week_states.keys())

    total = len(weeks_sorted)
    for i, week in enumerate(weeks_sorted, 1):
        state = week_states[week]
        raw_campaigns = state.get("campaigns", [])
        summary = state.get("summary", {})

        # Pydantic 모델 → dict 변환
        campaigns: List[Dict] = []
        for c in raw_campaigns:
            if hasattr(c, "model_dump"):
                campaigns.append(c.model_dump())
            elif isinstance(c, dict):
                campaigns.append(c)

        summary_dict: Dict
        if isinstance(summary, dict):
            summary_dict = summary
        elif hasattr(summary, "model_dump"):
            summary_dict = summary.model_dump()
        else:
            summary_dict = {}

        result = _run_single_week(week, campaigns, summary_dict)
        if result:
            results.append(result)
            sign = "+" if result["revenueDeltaPct"] >= 0 else ""
            print(
                f"  [{i:3d}/{total}] {week}: "
                f"실제 ${result['actualRevenue']:,.0f} → "
                f"기대 ${result['expectedRevenue']:,.0f} "
                f"({sign}{result['revenueDeltaPct']:.1f}%)"
            )

    if not results:
        return {"weeks": [], "summary": {}}

    improvements = [r["revenueDeltaPct"] for r in results]
    roi_improvements = [r["roiDelta"] for r in results]
    positive = [r for r in results if r["improved"]]

    avg_actual_roas = statistics.mean(r["actualROAS"] for r in results)
    avg_opt_roas = statistics.mean(r["expectedROAS"] for r in results)

    return {
        "weeks": results,
        "summary": {
            "totalWeeks": len(results),
            # 수익 개선
            "avgRevenueDeltaPct": round(statistics.mean(improvements), 2),
            "medianRevenueDeltaPct": round(statistics.median(improvements), 2),
            "totalActualRevenue": round(sum(r["actualRevenue"] for r in results), 2),
            "totalExpectedRevenue": round(sum(r["expectedRevenue"] for r in results), 2),
            "totalRevenueDelta": round(
                sum(r["expectedRevenue"] for r in results)
                - sum(r["actualRevenue"] for r in results),
                2,
            ),
            # 개선 주차
            "weeksImproved": len(positive),
            "weeksImprovedPct": round(len(positive) / len(results) * 100, 1),
            "bestWeek": max(results, key=lambda r: r["revenueDeltaPct"])["week"],
            "bestWeekImprovement": round(max(improvements), 2),
            "worstWeek": min(results, key=lambda r: r["revenueDeltaPct"])["week"],
            "worstWeekImprovement": round(min(improvements), 2),
            # ROI / ROAS
            "avgActualROI": round(statistics.mean(r["actualROI"] for r in results), 4),
            "avgOptimizedROI": round(statistics.mean(r["expectedROI"] for r in results), 4),
            "avgROIImprovement": round(statistics.mean(roi_improvements), 4),
            "avgActualROAS": round(avg_actual_roas, 4),
            "avgOptimizedROAS": round(avg_opt_roas, 4),
            "roasDeltaPct": round(
                (avg_opt_roas - avg_actual_roas) / avg_actual_roas * 100
                if avg_actual_roas
                else 0,
                2,
            ),
        },
    }
