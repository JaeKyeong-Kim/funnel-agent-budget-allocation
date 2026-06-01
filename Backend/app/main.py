from __future__ import annotations

import threading
from datetime import datetime, timezone
from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.data_loader import DataRepository
from app.db_adapter import get_adapter
from app.schemas import (
  ApproveRequest,
  ApprovalResponse,
  ChatRequest,
  ChatResponse,
  OptimizeRequest,
  OptimizationResult,
  PredictRequest,
  PredictResponse,
  ScenarioInsightRequest,
  ScenarioUpdateResponse,
  WeekSnapshot,
  WeeksResponse,
)
from app.services import ml, forecaster
from app.services.agent import _offline_agent, run_agent, run_agent_chat
from app.services.backtester import run_full_backtest

app = FastAPI(
  title="Marketing Budget Optimization API",
  version="1.0.0",
  description="Dataset-driven backend for the EDMOND AI marketing budget console with forecasting",
)

app.add_middleware(
  CORSMiddleware,
  allow_origins=["*"],
  allow_credentials=True,
  allow_methods=["*"],
  allow_headers=["*"],
)

repository = DataRepository(settings.dataset_path)

# DB 어댑터 (현재 CSV — 환경변수로 DB 전환 가능)
_db_adapter = get_adapter()

# ---------------------------------------------------------------------------
# EDMOND Agent 자율 분석 상태 저장소 (in-memory)
# ---------------------------------------------------------------------------
_agent_status: dict = {}      # week -> "idle"|"running"|"complete"|"error"
_agent_results: dict = {}     # week -> analysis dict
_agent_timestamps: dict = {}  # week -> ISO timestamp

# ---------------------------------------------------------------------------
# 백테스팅 결과 저장소 (in-memory)
# ---------------------------------------------------------------------------
_backtest_status: str = "idle"      # "idle"|"running"|"complete"|"error"
_backtest_results: dict = {}        # {weeks: [...], summary: {...}}
_backtest_started_at: str | None = None

# ---------------------------------------------------------------------------
# 파일 감시: Dataset/weekly/ 폴더에 새 CSV 추가 시 자동 리로드
# ---------------------------------------------------------------------------
_file_watcher_running = False

def _file_watcher_loop(interval_seconds: int = 60) -> None:
  """백그라운드 스레드: 주기적으로 weekly 디렉터리를 스캔하여 신규 파일 반영."""
  global _file_watcher_running
  _file_watcher_running = True
  print(f"👁️  [FileWatcher] 시작 — {interval_seconds}초마다 Dataset/weekly/ 스캔")
  import time
  while _file_watcher_running:
    time.sleep(interval_seconds)
    try:
      result = repository.reload_from_disk()
      if result["reloaded"]:
        print(f"🔄 [FileWatcher] 신규 주차 로드: {result['newWeeks']}")
        # 어댑터 캐시도 갱신
        _db_adapter.mark_loaded() if hasattr(_db_adapter, "mark_loaded") else None
    except Exception as exc:
      print(f"⚠️  [FileWatcher] 스캔 오류: {exc}")

# 앱 시작 시 파일 감시 스레드 시작
_watcher_thread = threading.Thread(target=_file_watcher_loop, daemon=True)
_watcher_thread.start()


def _run_agent_bg(week: str, campaigns: list, summary: dict, constraints: dict) -> None:
  """BackgroundTask: 에이전트 자율 분석 실행 (요청 완료 후 백그라운드 스레드)"""
  week_state = repository.week_states.get(week, {})
  holiday_context = week_state.get("holidayContext")
  trend_context = week_state.get("trendSignal")
  try:
    print(f"\U0001f916 [AUTO] EDMOND Agent 자동 분석 시작: {week}")
    # [POMDP] 최적 롤링 기간 자동 선택
    from app.services.pomdp import select_optimal_period
    period_result = select_optimal_period(repository.week_states, week)
    optimal_period = period_result.get("optimalPeriod", 1)
    print(f"   📊 [POMDP] 최적 period={optimal_period} (신뢰도={period_result['confidence']:.3f})")

    # 컨텍스트 초과 방지: 상위 60개 캠페인만 전달
    top_campaigns = sorted(campaigns, key=lambda c: c.get("spend", 0), reverse=True)[:60]

    # data_loader에서 이미 계산된 holidayContext + trendSignal 전달
    result = run_agent(
      week=week,
      campaigns=top_campaigns,
      summary=summary,
      constraints=constraints,
      historical_context={"optimalPeriod": optimal_period, "periodAnalysis": period_result},
      holiday_context=holiday_context,
      trend_context=trend_context,
    )
    _agent_results[week] = result
    _agent_status[week] = "complete"
    _agent_timestamps[week] = datetime.now(timezone.utc).isoformat()
    print(f"\u2705 [AUTO] EDMOND Agent 분석 완료: {week}")
  except Exception as exc:
    print(f"\u26a0\ufe0f [AUTO] EDMOND Agent 주 실행 실패 ({week}): {exc} — offline fallback 시도")
    try:
      fallback = _offline_agent(
        week=week,
        campaigns=sorted(campaigns, key=lambda c: c.get("spend", 0), reverse=True)[:60],
        summary=summary,
        constraints=constraints,
        holiday_context=holiday_context,
        trend_context=trend_context,
        scenario_inputs=None,
      )
      fallback.setdefault("agentMeta", {})
      fallback["agentMeta"]["fallbackReason"] = str(exc)
      fallback["agentMeta"]["executionMode"] = "offline_fallback"
      _agent_results[week] = fallback
      _agent_status[week] = "complete"
      _agent_timestamps[week] = datetime.now(timezone.utc).isoformat()
      print(f"\u2705 [AUTO] EDMOND Agent offline fallback 완료: {week}")
    except Exception as fallback_exc:
      _agent_status[week] = "error"
      print(f"\u274c [AUTO] EDMOND Agent 오류 ({week}): {fallback_exc}")


@app.get("/api/health")
def health_check():
  return {
    "status": "ok",
    "datasetPath": str(settings.dataset_path),
    "weeksLoaded": len(repository.week_summaries),
  }


@app.get("/api/weeks", response_model=WeeksResponse)
def list_weeks():
  return repository.list_weeks()


@app.get("/api/weeks/{week}", response_model=WeekSnapshot)
def week_snapshot(week: str, background_tasks: BackgroundTasks, period: int = 1):
  """
  Get week snapshot with optional multi-week aggregation.
  
  Args:
    week: Target week (e.g., "2025-W29")
    period: Number of weeks to aggregate (1-4). Default is 1.
  """
  try:
    if period < 1 or period > 4:
      raise HTTPException(status_code=400, detail="Period must be between 1 and 4")
    
    if period == 1:
      snapshot = repository.get_week_snapshot(week)
    else:
      snapshot = repository.get_aggregated_weeks(week, period)

    # period==1일 때만 자동 에이전트 트리거 (idle 상태일 때만)
    if period == 1 and _agent_status.get(week) not in ("running", "complete"):
      campaigns = [c.model_dump() for c in snapshot.campaigns]
      summary = snapshot.summary.model_dump()
      constraints_dict = snapshot.constraints.model_dump() if snapshot.constraints else {}
      _agent_status[week] = "running"
      background_tasks.add_task(_run_agent_bg, week, campaigns, summary, constraints_dict)

    return snapshot
  except ValueError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/predict", response_model=PredictResponse)
def predict(request: PredictRequest):
  predictions, metadata = ml.generate_predictions(request.campaigns)
  return PredictResponse(predictions=predictions, modelMetadata=metadata)


@app.post("/api/weeks/{week}/optimize", response_model=OptimizationResult)
def optimize(week: str, payload: OptimizeRequest, period: int = 1):
  try:
    return repository.optimize_week(week, payload, period)
  except ValueError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/weeks/{week}/approve", response_model=ApprovalResponse)
def approve(week: str, payload: ApproveRequest, period: int = 1):
  try:
    return repository.approve_week(week, payload, period)
  except ValueError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.post("/api/weeks/{week}/scenario", response_model=ScenarioUpdateResponse)
def add_scenario_insight(week: str, payload: ScenarioInsightRequest):
  try:
    insights, review, analysis = repository.add_scenario_insight(week, payload)
    return ScenarioUpdateResponse(
      scenarioInsights=insights,
      scenarioReview=review,
      llmAnalysis=analysis,
    )
  except ValueError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc


@app.get("/api/forecast/{target_week}")
def forecast_week(target_week: str, lookback: int = 4):
  """
  Forecast future week budget using historical patterns.
  
  Args:
    target_week: Target week to forecast (e.g., "2024-W48")
    lookback: Number of historical weeks to analyze (default: 4)
  
  Returns:
    Forecasted campaigns and metadata for the target week
  """
  try:
    result = repository.forecast_future_week(target_week, lookback)
    return result
  except ValueError as exc:
    raise HTTPException(status_code=400, detail=str(exc)) from exc
  except Exception as exc:
    raise HTTPException(status_code=500, detail=f"Forecasting failed: {str(exc)}") from exc


@app.post("/api/weeks/{week}/agent")
def agent_analyze(week: str, payload: OptimizeRequest, period: int = 1):
  """
  EDMOND Agent 직접 실행 엔드포인트.

  기존 /optimize는 고정 파이프라인으로 동작하지만,
  이 엔드포인트는 Agent가 Tool을 자율 선택·실행하여 분석·최적화를 수행합니다.

  Args:
    week: ISO 주간 (예: 2025-W32)
    payload: 제약조건 (OptimizeRequest와 동일 스키마)
    period: 롤링 집계 주수 (1-4)
  """
  try:
    if period < 1 or period > 4:
      raise HTTPException(status_code=400, detail="Period must be between 1 and 4")

    # 스냅샷 가져오기
    if period == 1:
      snapshot = repository.get_week_snapshot(week)
    else:
      snapshot = repository.get_aggregated_weeks(week, period)

    campaigns = [c.model_dump() for c in snapshot.campaigns]
    summary = snapshot.summary.model_dump()
    constraints = payload.constraints.model_dump()

    # data_loader에서 이미 계산된 holidayContext + trendSignal 전달
    week_state = repository.week_states.get(snapshot.week, {})
    holiday_ctx = week_state.get("holidayContext")
    trend_ctx = week_state.get("trendSignal")

    # EDMOND Agent 실행
    analysis = run_agent(
      week=snapshot.week,
      campaigns=campaigns,
      summary=summary,
      constraints=constraints,
      holiday_context=holiday_ctx,
      trend_context=trend_ctx,
      scenario_inputs=[s.model_dump() for s in snapshot.scenarioInsights],
    )

    return {
      "week": snapshot.week,
      "agentAnalysis": analysis,
      "agentMeta": analysis.get("agentMeta", {}),
      "toolsUsed": analysis.get("agentMeta", {}).get("toolsUsed", []),
      "iterations": analysis.get("agentMeta", {}).get("iterations", 0),
    }

  except ValueError as exc:
    raise HTTPException(status_code=404, detail=str(exc)) from exc
  except Exception as exc:
    raise HTTPException(status_code=500, detail=f"Agent error: {str(exc)}") from exc


@app.post("/api/chat", response_model=ChatResponse)
def agent_chat(payload: ChatRequest):
  """
  EDMOND Agent 실시간 채팅 엔드포인트.

  사용자의 자연어 질문에 에이전트가 Tool을 자율 실행하여 답변합니다.
  예산 조정 요청, 트렌드 분석, ROI 예측 등 마케팅 관련 모든 질문에 응답합니다.
  """
  try:
    # 해당 주 스냅샷 로드
    try:
      snapshot = repository.get_week_snapshot(payload.week)
    except (ValueError, KeyError):
      # 주간 데이터가 없으면 마지막 주 사용
      weeks_resp = repository.list_weeks()
      last_week = weeks_resp.weeks[-1].week if weeks_resp.weeks else payload.week
      snapshot = repository.get_week_snapshot(last_week)

    campaigns = [c.model_dump() for c in snapshot.campaigns]
    summary = snapshot.summary.model_dump()

    # constraints: 페이로드에 있으면 그것 사용, 없으면 스냅샷의 것 사용
    if payload.constraints:
      constraints = payload.constraints.model_dump()
    else:
      constraints = snapshot.constraints.model_dump() if snapshot.constraints else {}

    # 대화 히스토리 변환
    history = [{"role": m.role, "content": m.content} for m in payload.history]

    # 채팅 에이전트 실행
    result = run_agent_chat(
      week=payload.week,
      user_message=payload.message,
      campaigns=campaigns,
      summary=summary,
      constraints=constraints,
      history=history,
    )

    return ChatResponse(
      reply=result["reply"],
      agentMeta=result.get("agentMeta", {}),
      toolsUsed=result.get("toolsUsed", []),
      iterations=result.get("iterations", 0),
      budgetRecommendations=result.get("budgetRecommendations", []),
      keyInsights=result.get("keyInsights", []),
      anomalies=result.get("anomalies", []),
    )

  except Exception as exc:
    raise HTTPException(status_code=500, detail=f"Chat agent error: {str(exc)}") from exc


# ---------------------------------------------------------------------------
# Agent Control Center 엔드포인트
# ---------------------------------------------------------------------------

@app.get("/api/agent/status/{week}")
def agent_status_check(week: str):
  """EDMOND Agent 자율 분석 상태 조회."""
  return {
    "week": week,
    "status": _agent_status.get(week, "idle"),
    "runAt": _agent_timestamps.get(week),
    "analysis": _agent_results.get(week),
  }


@app.post("/api/agent/run/{week}")
def agent_run_trigger(week: str, background_tasks: BackgroundTasks):
  """EDMOND Agent 자율 분석 수동 트리거."""
  if _agent_status.get(week) == "running":
    return {"status": "running", "week": week, "message": "Agent already running"}

  try:
    snapshot = repository.get_week_snapshot(week)
    campaigns = sorted(
      [c.model_dump() for c in snapshot.campaigns],
      key=lambda c: c.get("spend", 0),
      reverse=True,
    )[:60]   # 컨텍스트 초과 방지: 상위 60개
    summary = snapshot.summary.model_dump()
    constraints_dict = snapshot.constraints.model_dump() if snapshot.constraints else {}

    _agent_status[week] = "running"
    background_tasks.add_task(_run_agent_bg, week, campaigns, summary, constraints_dict)
    return {"status": "running", "week": week, "message": "EDMOND Agent started"}
  except Exception as exc:
    raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# 데이터 관리 엔드포인트
# ---------------------------------------------------------------------------

@app.get("/api/data/status")
def data_status():
  """현재 로드된 데이터 상태 + DB 어댑터 정보 조회."""
  repo_status = repository.get_data_status()
  adapter_health = _db_adapter.health_check()
  return {
    **repo_status,
    "adapter": adapter_health,
    "fileWatcherActive": _file_watcher_running,
  }


@app.post("/api/data/reload")
def data_reload():
  """Dataset/weekly/ 폴더를 즉시 스캔하여 신규 CSV 반영."""
  try:
    result = repository.reload_from_disk()
    return {
      "reloaded": result["reloaded"],
      "newWeeks": result["newWeeks"],
      "totalWeeks": result["totalWeeks"],
      "message": (
        f"✅ {len(result['newWeeks'])}개 신규 주차 로드됨: {result['newWeeks']}"
        if result["reloaded"]
        else "✅ 변경 없음 — 데이터가 최신 상태입니다."
      ),
    }
  except Exception as exc:
    raise HTTPException(status_code=500, detail=str(exc)) from exc


# ---------------------------------------------------------------------------
# 백테스팅 엔드포인트
# ---------------------------------------------------------------------------

def _run_backtest_bg() -> None:
  """BackgroundTask: 97주 전체 백테스트 실행."""
  global _backtest_status, _backtest_results, _backtest_started_at
  try:
    _backtest_status = "running"
    _backtest_started_at = datetime.now(timezone.utc).isoformat()
    print(f"\n📊 [Backtester] 97주 백테스트 시작 — {_backtest_started_at}")
    _backtest_results = run_full_backtest(repository.week_states)
    _backtest_status = "complete"
    total = _backtest_results.get("summary", {}).get("totalWeeks", 0)
    avg_imp = _backtest_results.get("summary", {}).get("avgRevenueDeltaPct", 0)
    print(f"✅ [Backtester] 완료: {total}주 분석, 평균 개선율 {avg_imp:+.2f}%")
  except Exception as exc:
    _backtest_status = "error"
    print(f"❌ [Backtester] 오류: {exc}")


@app.post("/api/backtest")
def backtest_trigger(background_tasks: BackgroundTasks):
  """97주 백테스트 실행 트리거 (백그라운드)."""
  global _backtest_status
  if _backtest_status == "running":
    return {"status": "running", "message": "백테스트가 이미 실행 중입니다."}

  _backtest_status = "running"
  background_tasks.add_task(_run_backtest_bg)
  return {
    "status": "running",
    "message": f"97주 백테스트 시작됨 — 완료 후 /api/backtest/status 확인",
    "totalWeeks": len(repository.week_states),
  }


@app.get("/api/backtest/status")
def backtest_status():
  """백테스트 실행 상태 및 결과 조회."""
  return {
    "status": _backtest_status,
    "startedAt": _backtest_started_at,
    "results": _backtest_results if _backtest_status == "complete" else None,
  }
