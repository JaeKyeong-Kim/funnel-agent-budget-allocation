"""
EDMOND Agent - Expert Decision Model for Optimization and Narrative Discovery
OpenAI Function Calling 기반 ReAct + Reflexion + POMDP Agent

기존 파이프라인 (고정 순서):
  data → ml → llm → optimizer

새 구조 (Agent가 스스로 결정 + 자기 반성 + 불확실성 모델링):
  사용자 요청 → EDMOND Agent → POMDP 신념 상태 초기화
                → Tool 선택(Q(b,a) 기대 가치 기반)
                → 결과 검토 + Bayesian 신념 업데이트
                → Reflexion 품질 평가 → 낮으면 반성 주입
                → 반복 or 완료

## 학술적 근거
  ReAct:     Yao et al. (ICLR 2023)
  Reflexion: Shinn et al. (NeurIPS 2023)
  POMDP:     Kaelbling, Littman & Cassandra (AIJ 1998)
"""
from __future__ import annotations

import json
import time
from typing import Any, Dict, List, Optional

from openai import OpenAI

from app.config import settings
from app.services import ml as ml_service
from app.services import optimizer as optimizer_service
from app.services.trend_feed import get_trends_for_week
from app.services.marketing_intelligence import (
    generate_marketing_insights,
    get_campaign_timing_recommendations,
    get_seasonal_insights,
)
from app.services.forecaster import forecast_future_week
from app.services.pomdp import BeliefState, ReflexionMemory


# ---------------------------------------------------------------------------
# Tool 정의 (OpenAI Function Calling 스키마)
# ---------------------------------------------------------------------------

AGENT_TOOLS: List[Dict] = [
    {
        "type": "function",
        "function": {
            "name": "run_ml_prediction",
            "description": (
                "캠페인 리스트에 대해 ML 기반 ROI/ROAS 예측과 신뢰도 점수를 생성합니다. "
                "최적화 전에 반드시 실행해서 예측값을 확보하세요."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "campaigns": {
                        "type": "array",
                        "description": "캠페인 딕셔너리 리스트 (id, spend, roi, roas, ctr, cvr, segment 포함)",
                        "items": {"type": "object"},
                    }
                },
                "required": ["campaigns"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "run_optimization",
            "description": (
                "제약조건(예산 상한, 세그먼트 잠금, 채널 한도, 지역 요구사항, CTR 임계값 등)을 "
                "모두 충족하면서 ROI를 최대화하는 예산 배분을 계산합니다. "
                "run_ml_prediction 이후에 실행하세요."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "campaigns": {
                        "type": "array",
                        "description": "예측값(predictedROI 등)이 포함된 캠페인 리스트",
                        "items": {"type": "object"},
                    },
                    "constraints": {
                        "type": "object",
                        "description": "최적화 제약조건 (minSpendPerCampaign, maxTotalBudget, segmentLocks, channelLimits, geoRequirements, ctrThreshold)",
                    },
                },
                "required": ["campaigns", "constraints"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_trend_data",
            "description": (
                "해당 주(week)의 네일·뷰티 산업 실시간 트렌드, 소비자 행동, "
                "플랫폼 광고 인사이트를 가져옵니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "week": {
                        "type": "string",
                        "description": "ISO 주간 형식 (예: 2025-W32)",
                    }
                },
                "required": ["week"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_marketing_intelligence",
            "description": (
                "현재 주의 계절성, 휴일 이벤트, 캠페인 타이밍 권장사항, "
                "시장 상황(CPM 트렌드, 경쟁 강도)을 분석합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "week": {
                        "type": "string",
                        "description": "ISO 주간 형식 (예: 2025-W32)",
                    },
                    "campaigns": {
                        "type": "array",
                        "description": "캠페인 리스트 (타이밍 분석에 사용)",
                        "items": {"type": "object"},
                    },
                },
                "required": ["week", "campaigns"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_constraint_feasibility",
            "description": (
                "현재 캠페인 배분이 제약조건을 충족하는지 검증합니다. "
                "최적화 결과를 검토할 때 사용하세요. "
                "위반 항목과 원인을 반환합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "campaigns": {
                        "type": "array",
                        "description": "최적화된 캠페인 리스트 (recommendedSpend 포함)",
                        "items": {"type": "object"},
                    },
                    "constraints": {
                        "type": "object",
                        "description": "검증할 제약조건",
                    },
                },
                "required": ["campaigns", "constraints"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "identify_anomalies",
            "description": (
                "캠페인 데이터에서 이상치를 탐지합니다. "
                "ROI 급변, CTR 급락, 비정상적 지출 패턴 등을 식별합니다."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "campaigns": {
                        "type": "array",
                        "description": "분석할 캠페인 리스트",
                        "items": {"type": "object"},
                    },
                    "summary": {
                        "type": "object",
                        "description": "전체 주간 요약 (totalSpend, avgROI 등)",
                    },
                },
                "required": ["campaigns", "summary"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "generate_final_analysis",
            "description": (
                "모든 Tool 실행 결과를 종합하여 최종 EDMOND 분석 보고서를 생성합니다. "
                "다른 Tool을 모두 실행한 후 마지막에 이 Tool을 호출하세요."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "week": {"type": "string"},
                    "summary": {"type": "object"},
                    "ml_predictions": {
                        "type": "array",
                        "description": "run_ml_prediction 결과",
                        "items": {"type": "object"},
                    },
                    "optimized_campaigns": {
                        "type": "array",
                        "description": "run_optimization 결과",
                        "items": {"type": "object"},
                    },
                    "trends": {
                        "type": "array",
                        "description": "get_trend_data 결과",
                        "items": {"type": "object"},
                    },
                    "marketing_intelligence": {
                        "type": "object",
                        "description": "get_marketing_intelligence 결과",
                    },
                    "anomalies": {
                        "type": "array",
                        "description": "identify_anomalies 결과",
                        "items": {"type": "string"},
                    },
                    "constraint_notes": {
                        "type": "array",
                        "description": "check_constraint_feasibility 결과",
                        "items": {"type": "string"},
                    },
                    "holiday_context": {
                        "type": "object",
                        "description": "휴일 컨텍스트 정보",
                    },
                    "scenario_inputs": {
                        "type": "array",
                        "description": "사용자 시나리오 입력",
                        "items": {"type": "object"},
                    },
                },
                "required": ["week", "summary", "ml_predictions", "optimized_campaigns"],
            },
        },
    },
]


# ---------------------------------------------------------------------------
# Tool 실행 함수들 (기존 서비스 래핑)
# ---------------------------------------------------------------------------

def _tool_run_ml_prediction(campaigns: List[Dict], holiday_context: Optional[Dict] = None, trend_context: Optional[Dict] = None) -> Dict:
    """ml.py 래핑 — holiday_context + trend_context 전달 시 두 레이어 ROI multiplier 자동 적용"""
    predictions, metadata = ml_service.generate_predictions(campaigns, holiday_context=holiday_context, trend_context=trend_context)
    return {
        "predictions": predictions,
        "metadata": metadata,
        "count": len(predictions),
        "baselineROI": metadata.get("baselineROI", 0),
    }


def _tool_run_optimization(campaigns: List[Dict], constraints: Dict, holiday_context: Optional[Dict] = None, trend_context: Optional[Dict] = None) -> Dict:
    """optimizer.py 래핑 — holiday_context + trend_context 전달 시 spend headroom에 두 multiplier 곱셈 적용"""
    optimized, total_metrics, notes = optimizer_service.run_optimization(campaigns, constraints, holiday_context=holiday_context, trend_context=trend_context)
    return {
        "optimizedCampaigns": optimized,
        "totalMetrics": total_metrics,
        "constraintNotes": notes,
        "improvementPercent": total_metrics.get("improvementPercent", 0),
    }


def _tool_get_trend_data(week: str) -> Dict:
    """trend_feed.py 래핑"""
    trends = get_trends_for_week(week)
    return {
        "trends": trends,
        "count": len(trends),
        "week": week,
    }


def _tool_get_marketing_intelligence(week: str, campaigns: List[Dict]) -> Dict:
    """marketing_intelligence.py 래핑"""
    insights = generate_marketing_insights(week, campaigns)
    return {
        "seasonalInsights": insights.get("seasonal_insights", {}),
        "timingRecommendations": insights.get("timing_recommendations", {}),
        "upcomingHolidays": insights.get("upcoming_holidays", []),
        "week": week,
    }


def _tool_check_constraint_feasibility(campaigns: List[Dict], constraints: Dict) -> Dict:
    """제약조건 위반 검증"""
    violations = []
    notes = []

    min_spend = constraints.get("minSpendPerCampaign", 0)
    max_budget = constraints.get("maxTotalBudget", float("inf"))
    ctr_threshold = constraints.get("ctrThreshold", 0)
    channel_limits = {
        cl["channel"]: cl["maxSpend"]
        for cl in constraints.get("channelLimits", [])
        if cl.get("maxSpend", 0) > 0
    }
    geo_reqs = {
        gr["region"]: gr["minShare"]
        for gr in constraints.get("geoRequirements", [])
        if gr.get("minShare", 0) > 0
    }

    total_spend = sum(c.get("recommendedSpend", c.get("spend", 0)) for c in campaigns)

    # 총 예산 체크
    if total_spend > max_budget:
        violations.append(f"Total spend ${total_spend:,.0f} exceeds max budget ${max_budget:,.0f}")

    channel_totals: Dict[str, float] = {}
    for c in campaigns:
        spend = c.get("recommendedSpend", c.get("spend", 0))
        ch = c.get("channel", "")
        channel_totals[ch] = channel_totals.get(ch, 0) + spend

        # Min spend per campaign
        if spend < min_spend:
            violations.append(f"{c['campaign']}: spend ${spend:.0f} < min ${min_spend:.0f}")

        # CTR threshold
        if c.get("ctr", 0) < ctr_threshold:
            notes.append(f"{c['campaign']}: CTR {c.get('ctr', 0):.2f}% below threshold {ctr_threshold}%")

    # Channel limits
    for ch, limit in channel_limits.items():
        actual = channel_totals.get(ch, 0)
        if actual > limit:
            violations.append(f"Channel {ch}: ${actual:,.0f} exceeds limit ${limit:,.0f}")

    # Geo requirements
    for region, min_share in geo_reqs.items():
        region_spend = sum(
            c.get("recommendedSpend", c.get("spend", 0))
            for c in campaigns
            if c.get("region", "").lower() == region.lower()
        )
        actual_share = (region_spend / total_spend * 100) if total_spend else 0
        if actual_share < min_share:
            violations.append(f"Region {region}: {actual_share:.1f}% share < required {min_share}%")

    return {
        "feasible": len(violations) == 0,
        "violations": violations,
        "notes": notes,
        "totalSpend": round(total_spend, 2),
        "channelTotals": {k: round(v, 2) for k, v in channel_totals.items()},
    }


def _tool_identify_anomalies(campaigns: List[Dict], summary: Dict) -> Dict:
    """이상치 탐지"""
    anomalies = []
    avg_roi = summary.get("avgROI", 0)
    avg_roas = summary.get("avgROAS", 0)

    for c in campaigns:
        roi = c.get("roi", 0)
        roas = c.get("roas", 0)
        ctr = c.get("ctr", 0)
        cvr = c.get("cvr", 0)
        spend = c.get("spend", 0)
        name = c.get("campaign", "Unknown")

        # ROI 이상치
        if avg_roi > 0 and roi > avg_roi * 3:
            anomalies.append(f"{name}: Unusually high ROI {roi:.2f}x (avg: {avg_roi:.2f}x) — verify data")
        if avg_roi > 0 and roi < avg_roi * 0.2 and spend > 500:
            anomalies.append(f"{name}: Critically low ROI {roi:.2f}x vs avg {avg_roi:.2f}x — consider pausing")

        # CTR 이상치
        if ctr > 15:
            anomalies.append(f"{name}: CTR {ctr:.1f}% is abnormally high — possible click fraud")
        if spend > 1000 and ctr < 0.1:
            anomalies.append(f"{name}: Very low CTR {ctr:.2f}% with high spend — creative may be fatigued")

        # CVR 이상치
        if cvr > 50:
            anomalies.append(f"{name}: CVR {cvr:.1f}% is unrealistically high — check tracking")

    return {
        "anomalies": anomalies,
        "anomalyCount": len(anomalies),
        "campaignsAnalyzed": len(campaigns),
    }


def _tool_generate_final_analysis(
    week: str,
    summary: Dict,
    ml_predictions: List[Dict],
    optimized_campaigns: List[Dict],
    trends: Optional[List[Dict]] = None,
    marketing_intelligence: Optional[Dict] = None,
    anomalies: Optional[List[str]] = None,
    constraint_notes: Optional[List[str]] = None,
    holiday_context: Optional[Dict] = None,
    scenario_inputs: Optional[List[Dict]] = None,
) -> Dict:
    """
    모든 Tool 결과를 종합하여 구조화된 최종 분석 생성.
    LLM 추가 호출 없이 수집된 데이터를 직접 조합.
    """
    trends = trends or []
    anomalies = anomalies or []
    constraint_notes = constraint_notes or []
    marketing_intelligence = marketing_intelligence or {}

    # Top performers (예측 ROI 기준)
    sorted_by_roi = sorted(
        ml_predictions, key=lambda p: p.get("predictedROI", 0), reverse=True
    )
    top_performers = []
    for p in sorted_by_roi[:3]:
        conf = p.get("confidenceScore", 0)
        roi = p.get("predictedROI", 0)
        top_performers.append({
            "campaign": p.get("campaign", "Unknown"),
            "reason": (
                f"Predicted ROI {roi:.2f}x with confidence {conf:.0%}. "
                f"Strong CTR/CVR momentum driving above-average returns."
            ),
            "recommendation": (
                f"Increase budget by 15-20%. "
                f"Confidence score {conf:.0%} supports aggressive scaling."
            ),
        })

    # Risky segments (낮은 ROI + 높은 지출)
    bottom_by_roi = sorted(
        ml_predictions, key=lambda p: p.get("predictedROI", 0)
    )
    risky_segments = []
    for p in bottom_by_roi[:3]:
        roi = p.get("predictedROI", 0)
        risky_segments.append({
            "campaign": p.get("campaign", "Unknown"),
            "risk": "high" if roi < 1.0 else "medium",
            "reason": (
                f"Predicted ROI {roi:.2f}x below portfolio average "
                f"{summary.get('avgROI', 0):.2f}x. Low conversion efficiency detected."
            ),
            "mitigation": (
                "Refresh ad creatives, tighten audience targeting, "
                "or reallocate budget to higher-performing campaigns."
            ),
        })

    # Budget recommendations (최적화 결과 기반)
    budget_recs = []
    if optimized_campaigns:
        reducers = sorted(
            [c for c in optimized_campaigns if c.get("recommendedChange", 0) < -5],
            key=lambda c: c.get("recommendedChange", 0),
        )
        growers = sorted(
            [c for c in optimized_campaigns if c.get("recommendedChange", 0) > 5],
            key=lambda c: c.get("recommendedChange", 0),
            reverse=True,
        )
        for donor, recipient in zip(reducers[:2], growers[:2]):
            old_spend = donor.get("spend", 0)
            new_spend = donor.get("recommendedSpend", old_spend)
            amount = abs(old_spend - new_spend)
            budget_recs.append({
                "fromCampaign": donor.get("campaign", ""),
                "toCampaign": recipient.get("campaign", ""),
                "amount": round(amount, 2),
                "expectedROIGain": round(
                    recipient.get("predictedROI", 0) - donor.get("predictedROI", 0), 2
                ),
                "reasoning": (
                    f"Reallocate ${amount:,.0f} from underperforming "
                    f"'{donor.get('campaign', '')}' (predicted ROI {donor.get('predictedROI', 0):.2f}x) "
                    f"to high-potential '{recipient.get('campaign', '')}' "
                    f"(predicted ROI {recipient.get('predictedROI', 0):.2f}x)."
                ),
                "referencedTrends": [t.get("title", "") for t in trends[:2]],
            })

    # Forward look (휴일·시나리오 통합)
    forward_parts = []
    if holiday_context and holiday_context.get("daysAway", 99) > 0:
        days = holiday_context["daysAway"]
        forward_parts.append(
            f"{holiday_context['name']} is {days} days away — "
            f"{holiday_context.get('impact', 'plan budgets accordingly')}."
        )
    if scenario_inputs:
        user_notes = [n for n in scenario_inputs if n.get("source") == "user"]
        if user_notes:
            forward_parts.append(user_notes[-1].get("text", ""))
    if marketing_intelligence.get("seasonalInsights"):
        si = marketing_intelligence["seasonalInsights"]
        forward_parts.append(
            f"Current {si.get('season', '')} season: {si.get('market_conditions', '')}."
        )
    if not forward_parts:
        forward_parts.append(
            "No major seasonal triggers detected; maintain balanced spend with incremental tests."
        )
    forward_look = " ".join(forward_parts)

    # Key insights
    key_insights = [
        f"Portfolio average ROI: {summary.get('avgROI', 0):.2f}x across {len(ml_predictions)} campaigns.",
        f"Optimization improved expected ROI by "
        f"{(optimized_campaigns[0].get('recommendedChange', 0) if optimized_campaigns else 0):.1f}% on top campaigns.",
    ]
    if constraint_notes:
        key_insights.append(f"Constraint alerts: {'; '.join(constraint_notes[:2])}")
    if trends:
        key_insights.append(f"Market signal: {trends[0].get('title', '')} — {trends[0].get('description', '')[:80]}...")

    # Timing recommendations
    timing_recs = marketing_intelligence.get("timingRecommendations", {})
    if timing_recs.get("rationale"):
        key_insights.extend(timing_recs["rationale"][:2])

    # Evidence sources
    evidence_sources = []
    for t in trends[:3]:
        evidence_sources.append({
            "type": "trend",
            "description": f"{t.get('title', '')}: {t.get('description', '')[:100]}",
            "confidence": "high" if t.get("relevance", 0) > 0.8 else "medium",
            "source": t.get("source", "rule_based"),           # newsapi | google_rss | rule_based
            "sourceName": t.get("sourceName", "Seasonal Pattern Analysis"),
            "linkedInsight": key_insights[0] if key_insights else "",
        })
    if anomalies:
        for a in anomalies[:2]:
            evidence_sources.append({
                "type": "anomaly",
                "description": a,
                "confidence": "high",
                "source": "historical_data",
                "linkedInsight": "Anomaly detected — review before approving",
            })

    from datetime import datetime
    return {
        "summary": (
            f"Week {week}: ${summary.get('totalSpend', 0):,.0f} deployed across "
            f"{len(ml_predictions)} campaigns, generating "
            f"${summary.get('totalConversionValue', 0):,.0f} in conversion value "
            f"(avg ROI {summary.get('avgROI', 0):.2f}x). "
            f"Agent identified {len(anomalies)} anomalies and {len(budget_recs)} reallocation opportunities."
        ),
        "topPerformers": top_performers,
        "riskySegments": risky_segments,
        "budgetRecommendations": budget_recs,
        "anomalies": anomalies,
        "keyInsights": key_insights[:6],
        "forwardLook": forward_look,
        "evidenceSources": evidence_sources,
        "referencedTrends": trends,
        "generatedAt": datetime.utcnow().isoformat(),
        # Agent 전용 메타데이터
        "agentMeta": {
            "toolsUsed": [],  # 실행 중 채워짐
            "iterations": 0,
            "constraintNotes": constraint_notes,
        },
    }


# ---------------------------------------------------------------------------
# Tool 실행 디스패처
# ---------------------------------------------------------------------------

TOOL_DISPATCH = {
    "run_ml_prediction": lambda args: _tool_run_ml_prediction(**args),
    "run_optimization": lambda args: _tool_run_optimization(**args),
    "get_trend_data": lambda args: _tool_get_trend_data(**args),
    "get_marketing_intelligence": lambda args: _tool_get_marketing_intelligence(**args),
    "check_constraint_feasibility": lambda args: _tool_check_constraint_feasibility(**args),
    "identify_anomalies": lambda args: _tool_identify_anomalies(**args),
    "generate_final_analysis": lambda args: _tool_generate_final_analysis(**args),
}


def _safe_json_loads(raw: str, fallback: Optional[Dict[str, Any]] = None, *, label: str = "json") -> Dict[str, Any]:
    """LLM tool arguments can be malformed; recover with fallback instead of crashing the agent."""
    if fallback is None:
        fallback = {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else fallback
    except Exception as exc:
        print(f"⚠️  Failed to parse {label}: {exc} — using fallback")
        return fallback


def _execute_tool(tool_name: str, tool_args: Dict) -> Any:
    """Tool을 실행하고 결과를 JSON 문자열로 반환"""
    if tool_name not in TOOL_DISPATCH:
        return json.dumps({"error": f"Unknown tool: {tool_name}"})
    try:
        result = TOOL_DISPATCH[tool_name](tool_args)
        return json.dumps(result, default=str)
    except Exception as e:
        return json.dumps({"error": str(e), "tool": tool_name})


# ---------------------------------------------------------------------------
# EDMOND Agent 메인 루프 (ReAct 패턴)
# ---------------------------------------------------------------------------

def run_agent(
    week: str,
    campaigns: List[Dict],
    summary: Dict,
    constraints: Dict,
    historical_context: Optional[Dict] = None,
    holiday_context: Optional[Dict] = None,
    trend_context: Optional[Dict] = None,
    scenario_inputs: Optional[List[Dict]] = None,
    max_iterations: int = 10,
) -> Dict:
    """
    EDMOND Agent 실행.

    LLM이 스스로 Tool을 선택·실행하며 최적화 분석을 완료합니다.
    generate_final_analysis Tool이 호출되면 루프를 종료합니다.

    Args:
        week: ISO 주간 (예: 2025-W32)
        campaigns: 해당 주 캠페인 리스트
        summary: 주간 요약 메트릭
        constraints: 예산·채널·지역 제약조건
        historical_context: 전주 대비 트렌드
        holiday_context: 가까운 휴일 정보
        scenario_inputs: 사용자 시나리오 노트
        max_iterations: 최대 Tool 호출 횟수

    Returns:
        LLMAnalysis 스키마와 호환되는 최종 분석 딕셔너리
    """
    # OpenAI 키 없으면 폴백
    if not settings.openai_api_key:
        print("⚠️  No OpenAI API key — running agent in offline mode")
        return _offline_agent(week, campaigns, summary, constraints, holiday_context, trend_context, scenario_inputs)

    client = OpenAI(api_key=settings.openai_api_key, timeout=60.0, max_retries=2)

    # [POMDP] 캠페인 ROI 불확실성에 대한 신념 상태 초기화 (Kaelbling et al., 1998)
    # [Reflexion] 에피소드 내 자기 반성 메모리 초기화 (Shinn et al., NeurIPS 2023)
    belief_state = BeliefState(campaigns)
    reflexion_memory = ReflexionMemory()

    # 시스템 프롬프트: Agent 역할·전략 정의
    system_prompt = f"""You are EDMOND (Expert Decision Model for Optimization and Narrative Discovery), an autonomous marketing budget optimization agent.

Your goal: Produce the best possible budget allocation and analysis for week {week}.

## Strategy (follow this EXACT sequence — do NOT repeat tools):
1. run_ml_prediction → get ROI forecasts (ONCE only)
2. get_trend_data → market signals (ONCE only)
3. get_marketing_intelligence → seasonal insights (ONCE only)
4. run_optimization → compute optimal spend (ONCE only)
5. check_constraint_feasibility → verify constraints (ONCE only — do NOT repeat)
6. identify_anomalies → detect issues (ONCE only)
7. generate_final_analysis → produce final report (MUST call this to finish)

CRITICAL: Each tool must be called EXACTLY ONCE. Do NOT call the same tool multiple times.
After step 7, the analysis is complete. Stop immediately.

## Constraints (already provided — pass these to run_optimization):
{json.dumps(constraints, indent=2)}

## Campaign Count: {len(campaigns)}
## Week Summary: Total Spend ${summary.get('totalSpend', 0):,.0f}, Avg ROI {summary.get('avgROI', 0):.2f}x
{f"## Holiday Context: {holiday_context['name']} in {holiday_context['daysAway']} days — {holiday_context['impact']}" if holiday_context else "## No upcoming holidays"}

## POMDP Belief State (uncertainty-aware action selection):
{belief_state.as_prompt_context()}

## Optimal Rolling Period (POMDP period selection):
{historical_context.get('periodAnalysis', {}).get('reasoning', 'Period analysis not available — using raw weekly data.')}

## Reflexion Memory:
No prior reflections — first iteration. Verbal self-reflections will be injected dynamically if any tool result quality falls below threshold.

Execute all 7 steps in order. Generate final report. Do not repeat any tool."""

    # 초기 사용자 메시지
    user_message = (
        f"Analyze week {week} with {len(campaigns)} campaigns. "
        f"Total budget: ${summary.get('totalSpend', 0):,.0f}. "
        f"Run full optimization analysis and generate final report."
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_message},
    ]

    # Agent context: Tool 실행 중 누적되는 결과
    agent_context: Dict[str, Any] = {
        "ml_predictions": [],
        "optimized_campaigns": [],
        "trends": [],
        "marketing_intelligence": {},
        "anomalies": [],
        "constraint_notes": [],
        "tools_used": [],
        "iterations": 0,
    }

    final_analysis: Optional[Dict] = None
    start_time = time.time()

    print(f"\n🤖 EDMOND Agent starting for {week} ({len(campaigns)} campaigns)")

    # ReAct 루프
    for iteration in range(max_iterations):
        agent_context["iterations"] = iteration + 1
        elapsed = time.time() - start_time

        # 타임아웃 보호 (45초)
        if elapsed > 45:
            print(f"⏱️  Agent timeout at iteration {iteration + 1}")
            break

        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=AGENT_TOOLS,
                tool_choice="auto",
                temperature=0.3,
                max_tokens=1500,
            )
        except Exception as e:
            print(f"❌ OpenAI API error at iteration {iteration + 1}: {e}")
            break

        msg = response.choices[0].message
        finish_reason = response.choices[0].finish_reason

        # Tool 호출이 없으면 종료
        if finish_reason == "stop" or not msg.tool_calls:
            print(f"✅ Agent completed (no more tool calls) at iteration {iteration + 1}")
            break

        # Tool 실행
        messages.append(msg)  # assistant 메시지 추가

        # 이미 실행한 도구 캐시 (중복 실행 방지)
        _tool_cache: Dict[str, str] = {}

        tool_results = []
        for tool_call in msg.tool_calls:
            tool_name = tool_call.function.name
            tool_args = _safe_json_loads(
                tool_call.function.arguments,
                fallback={},
                label=f"tool arguments for {tool_name}",
            )

            # campaigns/constraints/summary 주입 (Agent가 빈 값을 넘길 경우 대비)
            if tool_name in ("run_ml_prediction", "identify_anomalies") and not tool_args.get("campaigns"):
                tool_args["campaigns"] = campaigns
            if tool_name == "identify_anomalies" and not tool_args.get("summary"):
                tool_args["summary"] = summary
            if tool_name == "run_optimization":
                if not tool_args.get("campaigns"):
                    tool_args["campaigns"] = agent_context["ml_predictions"] or campaigns
                if not tool_args.get("constraints"):
                    tool_args["constraints"] = constraints
            if tool_name in ("check_constraint_feasibility",) and not tool_args.get("campaigns"):
                tool_args["campaigns"] = agent_context["optimized_campaigns"] or campaigns
            if tool_name in ("get_trend_data", "get_marketing_intelligence") and not tool_args.get("week"):
                tool_args["week"] = week
            if tool_name == "get_marketing_intelligence" and not tool_args.get("campaigns"):
                tool_args["campaigns"] = campaigns

            # holiday_context 자동 주입: ML예측과 최적화 모두 공휴일 근접 multiplier 적용
            if tool_name in ("run_ml_prediction", "run_optimization") and holiday_context:
                tool_args.setdefault("holiday_context", holiday_context)
            # trend_context 자동 주입: 뉴스/시즌 신호 multiplier 적용
            if tool_name in ("run_ml_prediction", "run_optimization") and trend_context:
                tool_args.setdefault("trend_context", trend_context)

            # generate_final_analysis: context 자동 주입
            if tool_name == "generate_final_analysis":
                tool_args.setdefault("week", week)
                tool_args.setdefault("summary", summary)
                tool_args.setdefault("ml_predictions", agent_context["ml_predictions"])
                tool_args.setdefault("optimized_campaigns", agent_context["optimized_campaigns"])
                tool_args.setdefault("trends", agent_context["trends"])
                tool_args.setdefault("marketing_intelligence", agent_context["marketing_intelligence"])
                tool_args.setdefault("anomalies", agent_context["anomalies"])
                tool_args.setdefault("constraint_notes", agent_context["constraint_notes"])
                tool_args.setdefault("holiday_context", holiday_context)
                tool_args.setdefault("scenario_inputs", scenario_inputs)

            print(f"   🔧 [{iteration + 1}] Tool: {tool_name}")
            agent_context["tools_used"].append(tool_name)

            # 중복 실행 방지: 같은 도구가 이전 반복에서 이미 실행됐으면 캐시 반환
            _already_run = agent_context["tools_used"][:-1]  # 방금 추가한 것 제외
            if tool_name in _already_run and tool_name != "generate_final_analysis":
                print(f"   ⏭️  [{iteration + 1}] Skipping duplicate call: {tool_name}")
                result_str = json.dumps({"cached": True, "message": f"{tool_name} already executed — using previous result"})
            else:
                result_str = _execute_tool(tool_name, tool_args)

            result_data = _safe_json_loads(
                result_str,
                fallback={"error": f"invalid tool result for {tool_name}", "tool": tool_name},
                label=f"tool result for {tool_name}",
            )

            # [POMDP] 관측값으로 신념 상태 Bayesian 업데이트 ───────────────────────
            # Kalman Filter 근사: K = σ₀²/(σ₀²+σ_obs²), μ₁ = μ₀+K(z-μ₀)
            if not result_data.get("cached"):
                if tool_name == "run_ml_prediction":
                    _info_gain = belief_state.update_from_ml_predictions(
                        result_data.get("predictions", [])
                    )
                    print(f"   📊 Belief updated — info_gain={_info_gain:.3f}, "
                          f"uncertainty={belief_state.get_uncertainty_level()}")
                elif tool_name == "run_optimization":
                    belief_state.update_from_optimization(
                        result_data.get("optimizedCampaigns", [])
                    )

            # [Reflexion] 품질 평가 + 언어적 반성 기록 ───────────────────────────
            # Shinn et al. (NeurIPS 2023): 각 Tool 결과를 평가→반성→메모리 저장
            _quality = reflexion_memory.evaluate(
                tool_name, result_data, {"campaigns": campaigns}
            )
            reflexion_memory.record(tool_name, result_data, _quality)
            print(f"   🔍 Reflexion [{tool_name}]: quality={_quality:.2f}")
            # ─────────────────────────────────────────────────────────────────────

            # 결과를 context에 누적
            if tool_name == "run_ml_prediction":
                agent_context["ml_predictions"] = result_data.get("predictions", [])
            elif tool_name == "run_optimization":
                agent_context["optimized_campaigns"] = result_data.get("optimizedCampaigns", [])
                agent_context["constraint_notes"].extend(result_data.get("constraintNotes", []))
            elif tool_name == "get_trend_data":
                agent_context["trends"] = result_data.get("trends", [])
            elif tool_name == "get_marketing_intelligence":
                agent_context["marketing_intelligence"] = result_data
            elif tool_name == "identify_anomalies":
                agent_context["anomalies"] = result_data.get("anomalies", [])
            elif tool_name == "check_constraint_feasibility":
                if not result_data.get("feasible"):
                    agent_context["constraint_notes"].extend(result_data.get("violations", []))
            elif tool_name == "generate_final_analysis":
                # 최종 결과 — Agent 메타 주입 후 루프 종료
                period_info = historical_context.get("periodAnalysis", {}) if historical_context else {}
                result_data["agentMeta"] = {
                    "toolsUsed": agent_context["tools_used"],
                    "iterations": agent_context["iterations"],
                    "constraintNotes": agent_context["constraint_notes"],
                    "elapsedSeconds": round(time.time() - start_time, 1),
                    # [POMDP] 최적 period + 최종 신념 상태
                    "optimalPeriod": period_info.get("optimalPeriod", 1),
                    "periodConfidence": period_info.get("confidence", None),
                    "periodReasoning": period_info.get("reasoning", ""),
                    "beliefState": belief_state.as_prompt_context(agent_context["tools_used"]),
                    "uncertaintyLevel": belief_state.get_uncertainty_level(),
                    # [Reflexion] 에피소드 품질 요약
                    "avgQualityScore": round(reflexion_memory.get_average_quality(), 3),
                    "reflections": [
                        r["reflection"] for r in reflexion_memory.reflections
                        if r["quality"] < 0.75
                    ],
                }
                final_analysis = result_data

            tool_results.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result_str,
            })

        messages.extend(tool_results)

        # [Reflexion] 낮은 품질 결과 감지 시 반성 메시지를 다음 반복의 컨텍스트로 주입
        # Shinn et al.: "verbal reflection stored in episodic memory, prepended to next trial"
        if final_analysis is None:
            _reflection_msg = reflexion_memory.get_injection_message()
            if _reflection_msg:
                messages.append({"role": "user", "content": _reflection_msg})
                print(f"   💭 Reflexion injected at iteration {iteration + 1}")

        # generate_final_analysis가 호출됐으면 종료
        if final_analysis is not None:
            print(
                f"🎯 EDMOND Agent complete: {agent_context['iterations']} iterations, "
                f"{len(agent_context['tools_used'])} tool calls, "
                f"{round(time.time() - start_time, 1)}s"
            )
            return final_analysis

    # 루프 종료 후 최종 분석이 없으면 수집된 데이터로 직접 생성
    print("⚠️  Agent loop ended without generate_final_analysis — building from context")
    fallback = _tool_generate_final_analysis(
        week=week,
        summary=summary,
        ml_predictions=agent_context["ml_predictions"] or _tool_run_ml_prediction(campaigns)["predictions"],
        optimized_campaigns=agent_context["optimized_campaigns"],
        trends=agent_context["trends"],
        marketing_intelligence=agent_context["marketing_intelligence"],
        anomalies=agent_context["anomalies"],
        constraint_notes=agent_context["constraint_notes"],
        holiday_context=holiday_context,
        scenario_inputs=scenario_inputs,
    )
    fallback["agentMeta"] = {
        "toolsUsed": agent_context["tools_used"],
        "iterations": agent_context["iterations"],
        "constraintNotes": agent_context["constraint_notes"],
        "elapsedSeconds": round(time.time() - start_time, 1),
        # [POMDP] 최종 신념 상태
        "beliefState": belief_state.as_prompt_context(agent_context["tools_used"]),
        "uncertaintyLevel": belief_state.get_uncertainty_level(),
        # [Reflexion] 에피소드 품질 요약
        "avgQualityScore": round(reflexion_memory.get_average_quality(), 3),
        "reflections": [
            r["reflection"] for r in reflexion_memory.reflections
            if r["quality"] < 0.75
        ],
    }
    return fallback


# ---------------------------------------------------------------------------
# 오프라인 폴백 (API 키 없을 때)
# ---------------------------------------------------------------------------

def _offline_agent(
    week: str,
    campaigns: List[Dict],
    summary: Dict,
    constraints: Dict,
    holiday_context: Optional[Dict],
    trend_context: Optional[Dict],
    scenario_inputs: Optional[List[Dict]],
) -> Dict:
    """OpenAI 없이 Tool들을 직접 순차 실행"""
    print("🔌 Running offline agent (no LLM orchestration)")

    preds = _tool_run_ml_prediction(campaigns, holiday_context=holiday_context, trend_context=trend_context)
    opt = _tool_run_optimization(campaigns, constraints, holiday_context=holiday_context, trend_context=trend_context)
    anomaly = _tool_identify_anomalies(campaigns, summary)

    return _tool_generate_final_analysis(
        week=week,
        summary=summary,
        ml_predictions=preds["predictions"],
        optimized_campaigns=opt["optimizedCampaigns"],
        trends=[],
        marketing_intelligence={},
        anomalies=anomaly["anomalies"],
        constraint_notes=opt["constraintNotes"],
        holiday_context=holiday_context,
        scenario_inputs=scenario_inputs,
    )


# ---------------------------------------------------------------------------
# 채팅 모드 Agent
# ---------------------------------------------------------------------------

def run_agent_chat(
    week: str,
    user_message: str,
    campaigns: List[Dict],
    summary: Dict,
    constraints: Dict,
    history: Optional[List[Dict]] = None,
    max_iterations: int = 4,
) -> Dict:
    """
    실시간 채팅 모드 EDMOND Agent.

    사용자의 자연어 질문/요청을 이해하고 적절한 Tool을 실행한 후
    대화형 응답과 함께 구조화된 인사이트를 반환합니다.

    Args:
        week: ISO 주간 (예: 2025-W32)
        user_message: 사용자 자연어 질문
        campaigns: 해당 주 캠페인 리스트
        summary: 주간 요약 메트릭
        constraints: 예산·채널·지역 제약조건
        history: 이전 대화 기록 [{"role": "user"/"assistant", "content": "..."}]
        max_iterations: 최대 Tool 호출 횟수

    Returns:
        {reply, toolsUsed, iterations, budgetRecommendations, keyInsights, anomalies}
    """
    if not settings.openai_api_key:
        return {
            "reply": f"[오프라인 모드] 질문을 분석했습니다: {user_message}\n\n"
                     f"현재 {week} 주간 {len(campaigns)}개 캠페인이 로드되어 있으며, "
                     f"총 예산 ${summary.get('totalSpend', 0):,.0f}입니다. "
                     f"OPENAI_API_KEY를 설정하면 완전한 AI 분석을 이용할 수 있습니다.",
            "toolsUsed": [],
            "iterations": 0,
            "budgetRecommendations": [],
            "keyInsights": [f"Week {week}: {len(campaigns)} campaigns loaded"],
            "anomalies": [],
            "agentMeta": {},
        }

    client = OpenAI(api_key=settings.openai_api_key, timeout=60.0, max_retries=2)

    # [Reflexion] 채팅 세션용 경량 반성 메모리
    # (POMDP는 레이턴시 고려하여 생략 — 채팅에서는 2개 이하 Tool 사용으로 단순함)
    chat_reflexion = ReflexionMemory()

    system_prompt = f"""You are EDMOND (Expert Decision Model for Optimization and Narrative Discovery), 
an AI marketing budget optimization assistant for a beauty e-commerce brand.

You are helping a marketing manager analyze week {week}.
Current data: {len(campaigns)} campaigns, total spend ${summary.get('totalSpend', 0):,.0f}, 
average ROI {summary.get('avgROI', 0):.2f}x.

## Current Budget Constraints:
- Max Total Budget: ${constraints.get('maxTotalBudget', 0):,.0f}
- Min Spend Per Campaign: ${constraints.get('minSpendPerCampaign', 0):,.0f}
- CTR Threshold: {constraints.get('ctrThreshold', 0.5):.1%}

## CRITICAL TOOL USE RULES:
- Use AT MOST 2 tools per response, then give a text answer immediately
- Do NOT chain more than 2 tool calls — this causes timeouts
- For simple questions (greetings, general advice), answer WITHOUT tools
- Only use tools when user specifically asks for: predictions, optimization, trends, anomalies
- After calling tools, ALWAYS provide a text reply summarizing findings — do not call more tools

## Your Role:
- Answer marketing questions with data-driven insights
- When asked about budget changes, run ONLY run_optimization (1 tool)
- When asked about trends, use ONLY get_trend_data (1 tool)
- When asked about predictions, run ONLY run_ml_prediction (1 tool)
- When asked about anomalies, run ONLY identify_anomalies (1 tool)
- Always explain your reasoning in clear, business-friendly language
- Respond in Korean if the user writes in Korean, English if in English

## Guidelines:
- Be concise and actionable (under 300 words)
- Use specific numbers from the data
- Format budget amounts with $ and commas
- STOP after at most 2 tool calls and give your final text answer"""

    # 대화 히스토리 구성
    messages: List[Dict] = [{"role": "system", "content": system_prompt}]
    
    # 이전 대화 추가
    if history:
        for msg in history[-6:]:  # 최근 6개만 컨텍스트로 유지
            messages.append({"role": msg["role"], "content": msg["content"]})
    
    # 현재 사용자 메시지
    messages.append({"role": "user", "content": user_message})

    agent_context: Dict[str, Any] = {
        "tools_used": [],
        "iterations": 0,
        "budget_recommendations": [],
        "key_insights": [],
        "anomalies": [],
    }

    final_reply = ""
    start_time = time.time()

    print(f"\n💬 EDMOND Chat Agent: '{user_message[:60]}...' for {week}")

    for iteration in range(max_iterations):
        agent_context["iterations"] = iteration + 1

        if time.time() - start_time > 40:
            print(f"⏱️ Chat agent timeout at iteration {iteration + 1}")
            break

        try:
            response = client.chat.completions.create(
                model="gpt-4o-mini",
                messages=messages,
                tools=AGENT_TOOLS,
                tool_choice="auto",
                temperature=0.4,
                max_tokens=800,
            )
        except Exception as e:
            print(f"❌ Chat agent API error: {e}")
            final_reply = f"분석 중 오류가 발생했습니다: {e}"
            break

        msg = response.choices[0].message
        finish_reason = response.choices[0].finish_reason

        # 텍스트 응답 — 대화 완료
        if finish_reason == "stop" or not msg.tool_calls:
            final_reply = msg.content or "분석이 완료되었습니다."
            print(f"✅ Chat agent done at iteration {iteration + 1}")
            break

        # Tool 실행
        messages.append(msg)
        tool_results = []

        for tool_call in msg.tool_calls:
            tool_name = tool_call.function.name
            tool_args = _safe_json_loads(
                tool_call.function.arguments,
                fallback={},
                label=f"chat tool arguments for {tool_name}",
            )

            # 빈 인자 자동 주입
            if tool_name in ("run_ml_prediction", "identify_anomalies") and not tool_args.get("campaigns"):
                tool_args["campaigns"] = campaigns
            if tool_name == "identify_anomalies" and not tool_args.get("summary"):
                tool_args["summary"] = summary
            if tool_name == "run_optimization":
                if not tool_args.get("campaigns"):
                    tool_args["campaigns"] = campaigns
                if not tool_args.get("constraints"):
                    tool_args["constraints"] = constraints
            if tool_name in ("get_trend_data", "get_marketing_intelligence") and not tool_args.get("week"):
                tool_args["week"] = week
            if tool_name == "get_marketing_intelligence" and not tool_args.get("campaigns"):
                tool_args["campaigns"] = campaigns
            if tool_name == "generate_final_analysis":
                tool_args.setdefault("week", week)
                tool_args.setdefault("summary", summary)

            print(f"  🔧 [{iteration + 1}] {tool_name}")
            agent_context["tools_used"].append(tool_name)

            try:
                executor = TOOL_DISPATCH.get(tool_name)
                if executor:
                    result = executor(tool_args)
                    # 결과에서 인사이트 추출
                    if tool_name == "run_optimization" and "optimizedCampaigns" in result:
                        recs = []
                        for c in result["optimizedCampaigns"][:3]:
                            change = c.get("recommendedChange", 0)
                            if abs(change) > 100:
                                recs.append({
                                    "campaign": c.get("campaign", ""),
                                    "change": change,
                                    "recommendedSpend": c.get("recommendedSpend", 0),
                                })
                        agent_context["budget_recommendations"] = recs
                    if tool_name == "identify_anomalies" and "anomalies" in result:
                        agent_context["anomalies"] = result["anomalies"]
                    if tool_name == "generate_final_analysis":
                        agent_context["key_insights"] = result.get("keyInsights", [])
                    # [Reflexion] 채팅 모드 품질 평가
                    _cq = chat_reflexion.evaluate(tool_name, result, {"campaigns": campaigns})
                    chat_reflexion.record(tool_name, result, _cq)
                    print(f"  🔍 Chat reflexion [{tool_name}]: quality={_cq:.2f}")
                    result_str = json.dumps(result, ensure_ascii=False)[:2000]
                else:
                    result_str = json.dumps({"error": f"Unknown tool: {tool_name}"})
            except Exception as e:
                print(f"  ❌ Tool {tool_name} error: {e}")
                result_str = json.dumps({"error": str(e)})

            tool_results.append({
                "role": "tool",
                "tool_call_id": tool_call.id,
                "content": result_str,
            })

        messages.extend(tool_results)

    # 최종 응답이 없으면 마지막 메시지에서 추출
    if not final_reply:
        # 마지막 assistant 메시지 찾기
        for m in reversed(messages):
            if m.get("role") == "assistant" and isinstance(m, dict) and m.get("content"):
                final_reply = m["content"]
                break
        if not final_reply:
            final_reply = "분석이 완료되었습니다. 구체적인 질문을 해주시면 더 자세한 답변을 드릴 수 있습니다."

    return {
        "reply": final_reply,
        "toolsUsed": list(dict.fromkeys(agent_context["tools_used"])),
        "iterations": agent_context["iterations"],
        "budgetRecommendations": agent_context["budget_recommendations"],
        "keyInsights": agent_context["key_insights"],
        "anomalies": agent_context["anomalies"],
        "agentMeta": {
            "week": week,
            "campaignCount": len(campaigns),
            "executionTime": round(time.time() - start_time, 2),
            # [Reflexion] 채팅 세션 품질 요약
            "avgQualityScore": round(chat_reflexion.get_average_quality(), 3),
            "reflexionNotes": chat_reflexion.as_prompt_context(threshold=0.6),
        },
    }
