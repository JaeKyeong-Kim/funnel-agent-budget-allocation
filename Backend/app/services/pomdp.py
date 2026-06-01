"""
POMDP + Reflexion 구현 모듈
============================

## 학술적 근거

### POMDP (Partially Observable Markov Decision Process)
  Kaelbling, Littman & Cassandra (1998). "Planning and acting in partially
  observable stochastic domains." Artificial Intelligence, 101(1-2), 99-134.

  마케팅 예산 환경은 전형적인 POMDP입니다:
  - 진짜 캠페인 ROI는 직접 관측 불가 (노이즈 포함 추정치만 존재)
  - 에이전트는 부분적 관측(ML 예측, 실적 데이터)으로 신념 상태를 유지
  - 각 Tool 실행은 "행동(action)" — 새로운 관측을 유발
  - 목표: 불확실성을 줄이면서 기대 ROI 개선을 최대화

  신념 상태 업데이트: Kalman Filter 근사 Bayesian 필터링
    Prior:     μ₀, σ₀²  (실제 데이터 기반 초기 추정)
    Observation: z       (ML 예측값)
    Obs noise:  σ_obs²  = (1 - confidence)²
    Kalman gain: K = σ₀² / (σ₀² + σ_obs²)
    Posterior:  μ₁ = μ₀ + K(z - μ₀),  σ₁² = (1-K)σ₀²

### Reflexion
  Shinn, Cassano, Labash et al. (NeurIPS 2023).
  "Reflexion: Language agents with verbal reinforcement learning."

  에이전트가 실행 결과를 자기 평가(self-evaluation)하고,
  낮은 품질의 결과에 대해 언어적 반성(verbal reflection)을 생성·저장합니다.
  다음 반복에서 이 반성을 컨텍스트로 주입하여 같은 실수를 방지합니다.

  구현 차이: 원 논문은 LLM으로 반성을 생성하지만,
  비용 효율을 위해 규칙 기반 반성 생성 + LLM 프롬프트 주입 방식을 사용합니다.
"""
from __future__ import annotations

import math
from typing import Dict, List, Optional


# ---------------------------------------------------------------------------
# POMDP 신념 상태 (Belief State)
# ---------------------------------------------------------------------------

class BeliefState:
    """
    POMDP 신념 상태 — 캠페인별 ROI에 대한 불확실성을 가우시안 분포로 모델링.

    진짜 ROI는 관측 불가능한 숨겨진 상태(hidden state)입니다.
    우리가 갖는 것은 노이즈가 포함된 추정치(실적 데이터, ML 예측)뿐입니다.
    신념 상태는 이 불확실성을 명시적으로 확률 분포 N(μ, σ²)로 표현합니다.
    """

    def __init__(self, campaigns: List[Dict]) -> None:
        # 각 캠페인의 사전 신념: {campaign_id: {mu, sigma, observations}}
        self.beliefs: Dict[str, Dict] = {}
        for c in campaigns:
            roi = c.get("roi", 1.0)
            spend = max(c.get("spend", 1), 1)
            # 불확실성(σ): 지출이 적을수록, ROI 변동성이 클수록 높음
            sigma = max(0.2, abs(roi) * 0.4 + (100 / spend) * 0.01)
            sigma = min(sigma, 2.5)  # 상한
            cid = c.get("id", c.get("campaign", str(id(c))))
            self.beliefs[cid] = {
                "mu": roi,
                "sigma": sigma,
                "observations": 0,
            }
        self._entropy: float = self._compute_entropy()

    # ── Bayesian 업데이트 (Kalman Filter 근사) ────────────────────────────────

    def update_from_ml_predictions(self, predictions: List[Dict]) -> float:
        """
        ML 예측 관측값으로 신념 상태를 Bayesian 업데이트.

        Kalman Filter를 사용하는 이유:
          - 선형 가우시안 가정 하에서 Bayesian 업데이트의 최적 해
          - O(n) 시간 복잡도로 수백 캠페인도 실시간 처리 가능
          - 신뢰도 점수(confidence)를 관측 노이즈로 자연스럽게 변환

        Returns:
            information_gain: 엔트로피 감소량 (불확실성이 얼마나 줄었는지)
        """
        old_entropy = self._entropy

        for pred in predictions:
            cid = pred.get("campaignId", "")
            if cid not in self.beliefs:
                continue

            prior = self.beliefs[cid]
            z = pred.get("predictedROI", prior["mu"])           # 관측값
            confidence = pred.get("confidenceScore", 0.5)

            # 관측 노이즈: 신뢰도 낮을수록 노이즈 큼
            sigma_obs = (1.0 - confidence) * 2.0 + 0.1

            # Kalman gain: 사전 불확실성이 높을수록 관측을 더 신뢰
            k = prior["sigma"] ** 2 / (prior["sigma"] ** 2 + sigma_obs ** 2)

            # 사후 분포 업데이트
            prior["mu"] = prior["mu"] + k * (z - prior["mu"])
            prior["sigma"] = (1 - k) * prior["sigma"]
            prior["observations"] += 1

        self._entropy = self._compute_entropy()
        return max(0.0, old_entropy - self._entropy)  # information gain

    def update_from_optimization(self, optimized_campaigns: List[Dict]) -> None:
        """최적화 결과로 추가 신념 업데이트 (recommendedSpend 반영)."""
        for c in optimized_campaigns:
            cid = c.get("id", "")
            if cid in self.beliefs and c.get("predictedROI") is not None:
                pred_roi = c["predictedROI"]
                # 최적화 후 예측: 관측 노이즈 0.3 (중간 신뢰도)
                sigma_obs = 0.3
                prior = self.beliefs[cid]
                k = prior["sigma"] ** 2 / (prior["sigma"] ** 2 + sigma_obs ** 2)
                prior["mu"] = prior["mu"] + k * (pred_roi - prior["mu"])
                prior["sigma"] = (1 - k) * prior["sigma"]

    # ── POMDP 정책: 행동 가치 추정 Q(b, a) ───────────────────────────────────

    def get_action_value(self, tool_name: str, tools_used: List[str]) -> float:
        """
        현재 신념 상태 b에서 행동(Tool 선택) a의 기대 가치 Q(b, a).

        POMDP 정책의 핵심: 에이전트는 기대 누적 보상을 최대화하는 행동을 선택.
        여기서 보상은 "정보 이득 + ROI 개선"으로 정의됩니다.
        """
        if tool_name in tools_used:
            return -10.0  # 중복 실행: 페널티

        u = self._entropy  # 현재 불확실성 수준

        if tool_name == "run_ml_prediction":
            # 불확실성이 높을수록 ML 예측이 정보 이득이 큼
            return 4.0 + u * 0.8

        elif tool_name == "get_trend_data":
            return 2.5

        elif tool_name == "get_marketing_intelligence":
            return 2.2

        elif tool_name == "run_optimization":
            # ML 없이 최적화는 비효율적
            base = 3.0 if "run_ml_prediction" in tools_used else 1.0
            return base

        elif tool_name == "check_constraint_feasibility":
            # 최적화 후에만 의미 있음
            return 2.0 if "run_optimization" in tools_used else 0.3

        elif tool_name == "identify_anomalies":
            # 불확실성이 높으면 이상 탐지도 중요
            return 1.8 + u * 0.4

        elif tool_name == "generate_final_analysis":
            # 핵심 Tool 3개 이상 실행됐을 때만 가치 높음
            core = {"run_ml_prediction", "run_optimization"}
            return 6.0 if core.issubset(set(tools_used)) else -2.0

        return 0.5

    def get_recommended_sequence(self, available_tools: List[str]) -> List[str]:
        """신념 상태 기반 최적 Tool 실행 순서 추천."""
        values = {t: self.get_action_value(t, []) for t in available_tools}
        return sorted(available_tools, key=lambda t: values[t], reverse=True)

    # ── 보조 메서드 ───────────────────────────────────────────────────────────

    def _compute_entropy(self) -> float:
        """가우시안 신념의 평균 미분 엔트로피: H = 0.5 * ln(2πeσ²)."""
        entropies = []
        for b in self.beliefs.values():
            if b["sigma"] > 0:
                entropies.append(0.5 * math.log(2 * math.pi * math.e * b["sigma"] ** 2))
        return sum(entropies) / len(entropies) if entropies else 0.0

    def get_uncertainty_level(self) -> str:
        if self._entropy > 1.5:
            return "HIGH"
        elif self._entropy > 0.8:
            return "MEDIUM"
        return "LOW"

    def get_most_uncertain_campaigns(self, top_k: int = 3) -> List[str]:
        """가장 불확실성이 높은 캠페인 목록 (추가 관측이 필요한 것들)."""
        sorted_beliefs = sorted(
            self.beliefs.items(), key=lambda x: x[1]["sigma"], reverse=True
        )
        return [cid[:40] for cid, _ in sorted_beliefs[:top_k]]

    def as_prompt_context(self, tools_used: List[str] = None) -> str:
        """신념 상태를 LLM 프롬프트용 텍스트로 변환."""
        tools_used = tools_used or []
        all_tool_names = [
            "run_ml_prediction", "get_trend_data", "get_marketing_intelligence",
            "run_optimization", "check_constraint_feasibility",
            "identify_anomalies", "generate_final_analysis",
        ]
        # 실행 안 한 Tool들의 가치 계산
        remaining = [t for t in all_tool_names if t not in tools_used]
        if not remaining:
            return "## Belief State: All tools executed — proceed to generate_final_analysis."

        values = {t: self.get_action_value(t, tools_used) for t in remaining}
        sorted_vals = sorted(values.items(), key=lambda x: x[1], reverse=True)
        val_str = ", ".join(f"{t}={v:.1f}" for t, v in sorted_vals[:4])

        uncertain = self.get_most_uncertain_campaigns()

        return (
            f"## POMDP Belief State\n"
            f"  Uncertainty: {self.get_uncertainty_level()} (entropy={self._entropy:.2f})\n"
            f"  High-uncertainty campaigns: {uncertain}\n"
            f"  Remaining action values: {val_str}\n"
            f"  → Best next action: {sorted_vals[0][0]}"
        )


# ---------------------------------------------------------------------------
# Reflexion 메모리
# ---------------------------------------------------------------------------

class ReflexionMemory:
    """
    Reflexion 패턴 — 실행 결과의 품질을 평가하고 언어적 반성을 생성·저장.

    원 논문 (Shinn et al., NeurIPS 2023)과의 차이:
      - 원 논문: LLM이 반성을 생성 (추가 API 호출 필요)
      - 본 구현: 규칙 기반 품질 평가 + 템플릿 기반 반성 생성 (비용 절감)
      - 반성은 다음 LLM 호출의 시스템 메시지에 주입되어 동일한 효과
    """

    def __init__(self) -> None:
        self.reflections: List[Dict] = []
        self._total_quality: float = 0.0
        self._count: int = 0

    # ── 품질 평가 ─────────────────────────────────────────────────────────────

    def evaluate(self, tool_name: str, result: Dict, context: Dict = None) -> float:
        """
        Tool 실행 결과의 품질 점수 (0.0 ~ 1.0).

        Reflexion 논문의 "evaluator" 역할:
          1.0 = 완전 성공
          0.5~0.8 = 부분 성공 (개선 여지 있음)
          0.0~0.5 = 실패 또는 심각한 문제
        """
        context = context or {}

        # 에러는 즉시 0점
        if "error" in result or result.get("cached"):
            return 0.1

        if tool_name == "run_ml_prediction":
            count = result.get("count", 0)
            total_campaigns = len(context.get("campaigns", [])) or 1
            baseline = result.get("baselineROI", 0)
            coverage = count / total_campaigns
            roi_quality = min(1.0, baseline / 2.0)  # 2.0x ROI를 만점 기준
            return round(coverage * 0.6 + roi_quality * 0.4, 3)

        elif tool_name == "run_optimization":
            improvement = result.get("improvementPercent", 0)
            if improvement >= 10:
                return 1.0
            elif improvement >= 0:
                return 0.5 + improvement / 20  # 0~10% → 0.5~1.0
            else:
                return 0.3  # 개선 없음 → 제약이 너무 타이트할 가능성

        elif tool_name == "check_constraint_feasibility":
            return 1.0 if result.get("feasible") else 0.35

        elif tool_name == "identify_anomalies":
            analyzed = max(result.get("campaignsAnalyzed", 1), 1)
            anomaly_count = result.get("anomalyCount", 0)
            ratio = anomaly_count / analyzed
            # 30% 이상 이상치는 데이터 품질 문제 의심
            return 1.0 if ratio < 0.1 else (0.7 if ratio < 0.3 else 0.4)

        elif tool_name == "generate_final_analysis":
            has_insights = len(result.get("keyInsights", [])) >= 2
            has_recs = len(result.get("budgetRecommendations", [])) >= 1
            has_summary = bool(result.get("summary", ""))
            return (has_insights * 0.4 + has_recs * 0.4 + has_summary * 0.2)

        elif tool_name in ("get_trend_data", "get_marketing_intelligence"):
            # 데이터가 있으면 성공
            return 0.9 if result.get("count", 1) > 0 or result.get("seasonalInsights") else 0.5

        return 0.7  # 기본값

    # ── 반성 생성 ─────────────────────────────────────────────────────────────

    def _generate_reflection(self, tool_name: str, result: Dict, quality: float) -> str:
        """품질 점수 기반 언어적 반성 생성."""
        if quality >= 0.85:
            return f"[{tool_name}] HIGH quality ({quality:.2f}) — results reliable, proceed with confidence."

        # 낮은 품질별 구체적 반성
        low_quality_reflections = {
            "run_ml_prediction": (
                f"[run_ml_prediction] MEDIUM/LOW quality ({quality:.2f}). "
                "Coverage or baseline ROI below expectation. "
                "Insight: campaigns with spend=0 or missing ROI reduce prediction quality. "
                "Adjustment: weight findings by confidenceScore in downstream analysis."
            ),
            "run_optimization": (
                f"[run_optimization] LOW improvement ({quality:.2f}). "
                "Possible causes: budget constraint too tight (maxTotalBudget ≈ current spend), "
                "or all campaigns already near optimal allocation. "
                "Insight: focus final report on campaign-level reallocation rather than total budget change."
            ),
            "check_constraint_feasibility": (
                f"[check_constraint_feasibility] Violations detected ({quality:.2f}). "
                "Optimization result violates one or more constraints. "
                "Insight: report violations explicitly in final analysis. "
                "Adjustment: this is expected when budget is tight — document constraint trade-offs."
            ),
            "identify_anomalies": (
                f"[identify_anomalies] High anomaly rate ({quality:.2f}). "
                "Many campaigns flagged — possible data quality issues or tracking errors. "
                "Insight: flag data quality concern in final report rather than treating all as real anomalies."
            ),
            "generate_final_analysis": (
                f"[generate_final_analysis] Incomplete report ({quality:.2f}). "
                "Missing insights or budget recommendations. "
                "Insight: ensure ml_predictions and optimized_campaigns were populated before calling this tool."
            ),
        }

        return low_quality_reflections.get(
            tool_name,
            f"[{tool_name}] Quality {quality:.2f} — result acceptable but not optimal."
        )

    # ── 기록 및 조회 ──────────────────────────────────────────────────────────

    def record(self, tool_name: str, result: Dict, quality: float) -> str:
        """반성을 메모리에 기록하고 반성 텍스트를 반환."""
        reflection_text = self._generate_reflection(tool_name, result, quality)
        self.reflections.append({
            "tool": tool_name,
            "quality": quality,
            "reflection": reflection_text,
        })
        self._total_quality += quality
        self._count += 1
        return reflection_text

    def get_average_quality(self) -> float:
        return self._total_quality / self._count if self._count > 0 else 1.0

    def has_low_quality_results(self, threshold: float = 0.6) -> bool:
        return any(r["quality"] < threshold for r in self.reflections)

    def as_prompt_context(self, threshold: float = 0.75) -> str:
        """
        낮은 품질 반성들을 LLM 프롬프트 컨텍스트로 변환.
        Reflexion 논문의 "반성 메모리 → 다음 시도 컨텍스트 주입" 구조를 구현.
        """
        low = [r for r in self.reflections if r["quality"] < threshold]
        if not low:
            return ""
        lines = ["## Self-Reflection Memory (adjust strategy based on these):"]
        for r in low[-4:]:  # 최근 4개만
            lines.append(f"  {r['reflection']}")
        return "\n".join(lines)

    def get_injection_message(self) -> Optional[str]:
        """
        낮은 품질 결과가 있을 때 LLM에 주입할 반성 메시지.
        ReAct 루프 내 동적 메시지로 삽입됩니다.
        """
        context = self.as_prompt_context(threshold=0.6)
        if not context:
            return None
        return (
            f"{context}\n\n"
            "Based on these reflections, adjust your next tool call or interpretation. "
            "If constraint violations were detected, acknowledge them in the final report. "
            "If optimization showed low improvement, explain why in the analysis."
        )


# ---------------------------------------------------------------------------
# POMDP 기반 최적 Rolling Period 자동 선택
# ---------------------------------------------------------------------------

import statistics as _stats


def select_optimal_period(week_states: Dict, current_week: str) -> Dict:
    """
    POMDP 신념 상태 기반 최적 롤링 기간(period=1~4) 자동 선택.

    ## 원리
    - 에이전트는 마케팅 캠페인의 진짜 ROI를 직접 관측할 수 없음 (POMDP)
    - 여러 주간을 집계할수록 노이즈가 줄어들어 신념 분포가 수렴 (↓ entropy)
    - 단, 너무 긴 윈도우는 계절성 변화를 놓침 (↑ bias)
    - 최적 기간: 변동계수(CV = std/mean)가 최소인 period
      = 신호 품질이 높고(노이즈 적음), POMDP 정보 이득이 최대인 관측 창

    Args:
        week_states: DataRepository.week_states (week → state dict)
        current_week: 현재 분석 주차 (이 주차 이전 데이터만 사용)

    Returns:
        {
          optimalPeriod: int,        # 1-4 최적 주간 수
          confidence: float,         # 신호 품질 (0-1, 높을수록 좋음)
          periodStats: {...},        # 각 period별 통계
          reasoning: str,            # 선택 이유 (프롬프트 주입용)
        }
    """
    available_weeks = sorted([w for w in week_states.keys() if w <= current_week])
    if len(available_weeks) < 2:
        return {
            "optimalPeriod": 1,
            "confidence": 0.5,
            "periodStats": {},
            "reasoning": "Insufficient historical weeks — defaulting to period=1.",
        }

    period_stats: Dict[int, Dict] = {}

    for period in range(1, 5):
        weeks_to_use = available_weeks[-period:] if len(available_weeks) >= period else available_weeks
        all_rois: List[float] = []

        for w in weeks_to_use:
            state = week_states.get(w, {})
            campaigns = state.get("campaigns", [])
            for c in campaigns:
                roi = c.roi if hasattr(c, "roi") else c.get("roi", None)
                if roi is not None and not math.isnan(float(roi)):
                    all_rois.append(float(roi))

        if len(all_rois) < 2:
            continue

        mean_roi = _stats.mean(all_rois)
        std_roi = _stats.stdev(all_rois)
        # CV (변동계수): 낮을수록 안정적 신호
        cv = std_roi / max(abs(mean_roi), 1e-6)
        # 신호 품질: CV 기반 Sigmoid-like 변환 (0=최악, 1=완벽)
        signal_quality = 1.0 / (1.0 + cv)
        # 정보 이득: 샘플 수가 많을수록 높음, 단 4주 이상이면 포화
        sample_bonus = min(len(weeks_to_use) / 4.0, 1.0) * 0.1
        composite_score = signal_quality + sample_bonus

        period_stats[period] = {
            "cv": round(cv, 4),
            "signalQuality": round(signal_quality, 4),
            "compositeScore": round(composite_score, 4),
            "sampleSize": len(all_rois),
            "weeksUsed": weeks_to_use,
            "meanROI": round(mean_roi, 4),
            "stdROI": round(std_roi, 4),
        }

    if not period_stats:
        return {
            "optimalPeriod": 1,
            "confidence": 0.5,
            "periodStats": {},
            "reasoning": "No sufficient data for period analysis — defaulting to period=1.",
        }

    # POMDP 정책: composite_score를 최대화하는 period 선택
    optimal = max(period_stats, key=lambda p: period_stats[p]["compositeScore"])
    best = period_stats[optimal]

    return {
        "optimalPeriod": optimal,
        "confidence": round(best["signalQuality"], 3),
        "periodStats": {
            str(p): {k: v for k, v in s.items() if k != "weeksUsed"}
            for p, s in period_stats.items()
        },
        "reasoning": (
            f"Period {optimal} selected — CV={best['cv']:.3f} (lowest noise), "
            f"signal_quality={best['signalQuality']:.3f}, "
            f"sample_size={best['sampleSize']} campaigns over {len(best['weeksUsed'])} weeks. "
            f"POMDP belief entropy minimized at this aggregation window."
        ),
    }
