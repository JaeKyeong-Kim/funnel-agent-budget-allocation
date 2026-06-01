/**
 * EDMOND Agent Control Center
 *
 * Salesforce Agentforce 스타일의 자율 에이전트 대시보드.
 * - 에이전트가 자동으로 주간 분석을 실행 (Proactive)
 * - 추론 과정 실시간 시각화 (Transparent)
 * - 추천 예산을 클릭 한 번으로 집행 (Actionable)
 * - 인간 검토 → 승인 → 실행 워크플로우 (Human-in-the-Loop)
 */
import { useEffect, useRef, useState } from 'react';
import {
  AlertTriangle,
  Bot,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  CircleDot,
  Clock,
  DollarSign,
  Lightbulb,
  Loader2,
  Play,
  RefreshCw,
  Sparkles,
  TrendingUp,
  XCircle,
  Zap,
} from 'lucide-react';
import { ConstraintSettings } from '../types';

interface AgentAnalysis {
  summary?: string;
  keyInsights?: string[];
  topPerformers?: { campaign: string; reason: string; recommendation: string }[];
  riskySegments?: { campaign: string; risk: string; reason: string; mitigation: string }[];
  budgetRecommendations?: {
    fromCampaign?: string;
    toCampaign?: string;
    amount?: number;
    expectedROIGain?: number;
    reasoning?: string;
  }[];
  anomalies?: string[];
  agentMeta?: {
    toolsUsed?: string[];
    iterations?: number;
    executionTime?: number;
    // [POMDP] Kaelbling et al. (1998) — 최적 기간 자동 선택
    beliefState?: string;
    uncertaintyLevel?: 'LOW' | 'MEDIUM' | 'HIGH';
    optimalPeriod?: number;
    periodConfidence?: number;
    periodReasoning?: string;
    // [Reflexion] Shinn et al. (NeurIPS 2023)
    avgQualityScore?: number;
    reflections?: string[];
    reflexionNotes?: string;
  };
  generatedAt?: string;
}

interface AgentStatus {
  week: string;
  status: 'idle' | 'running' | 'complete' | 'error';
  runAt?: string;
  analysis?: AgentAnalysis;
}

interface Props {
  currentWeek: string;
  constraints?: ConstraintSettings;
  onApplyRecommendations: (constraints: ConstraintSettings) => Promise<void>;
}

const TOOL_META: Record<string, { label: string; icon: string; color: string }> = {
  run_ml_prediction: { label: 'ML ROI 예측', icon: '🧠', color: 'text-purple-600' },
  get_trend_data: { label: '시장 트렌드 분석', icon: '📈', color: 'text-green-600' },
  get_marketing_intelligence: { label: '마케팅 인텔리전스', icon: '🎯', color: 'text-orange-600' },
  run_optimization: { label: '예산 최적화', icon: '⚡', color: 'text-blue-600' },
  check_constraint_feasibility: { label: '제약조건 검증', icon: '✅', color: 'text-teal-600' },
  identify_anomalies: { label: '이상 징후 탐지', icon: '🔍', color: 'text-red-600' },
  generate_final_analysis: { label: '최종 보고서 생성', icon: '📊', color: 'text-indigo-600' },
};

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  `${window.location.protocol}//${window.location.hostname}:8000/api`;

export function AgentControlCenter({ currentWeek, constraints, onApplyRecommendations }: Props) {
  const [agentData, setAgentData] = useState<AgentStatus | null>(null);
  const [isApplying, setIsApplying] = useState(false);
  const [applySuccess, setApplySuccess] = useState(false);
  const [showDetails, setShowDetails] = useState(false);
  const [showInsights, setShowInsights] = useState(true);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPoll = () => {
    if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
  };

  const fetchStatus = async (week: string): Promise<AgentStatus> => {
    const res = await fetch(`${API_BASE}/agent/status/${week}`);
    return res.json();
  };

  const triggerAgent = async (week: string) => {
    await fetch(`${API_BASE}/agent/run/${week}`, { method: 'POST' });
    setAgentData((prev) => prev ? { ...prev, status: 'running' } : { week, status: 'running' });
  };

  // 주간 변경 시: 상태 확인 → idle이면 자동 트리거
  useEffect(() => {
    stopPoll();
    setApplySuccess(false);

    const init = async () => {
      try {
        const data = await fetchStatus(currentWeek);
        setAgentData(data);

        if (data.status === 'idle') {
          await triggerAgent(currentWeek);
        }

        if (data.status === 'running') {
          startPoll(currentWeek);
        }
      } catch (e) {
        console.error('Agent status fetch error:', e);
      }
    };

    init();
    return () => stopPoll();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWeek]);

  const startPoll = (week: string) => {
    stopPoll();
    pollRef.current = setInterval(async () => {
      try {
        const data = await fetchStatus(week);
        setAgentData(data);
        if (data.status !== 'running') {
          stopPoll();
        }
      } catch {
        stopPoll();
      }
    }, 3000);
  };

  // 상태가 running으로 바뀌면 폴링 시작
  useEffect(() => {
    if (agentData?.status === 'running' && !pollRef.current) {
      startPoll(currentWeek);
    }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentData?.status]);

  const handleRerun = async () => {
    stopPoll();
    setAgentData((prev) => prev ? { ...prev, status: 'running', analysis: undefined } : null);
    setApplySuccess(false);
    await triggerAgent(currentWeek);
    startPoll(currentWeek);
  };

  const handleApply = async () => {
    if (!constraints) return;
    setIsApplying(true);
    try {
      await onApplyRecommendations(constraints);
      setApplySuccess(true);
      setTimeout(() => setApplySuccess(false), 4000);
    } finally {
      setIsApplying(false);
    }
  };

  const status = agentData?.status ?? 'idle';
  const analysis = agentData?.analysis;
  const toolsUsed = analysis?.agentMeta?.toolsUsed ?? [];
  const executionTime = analysis?.agentMeta?.executionTime;

  // ── 상태 배지 ──────────────────────────────────────────────
  const StatusBadge = () => {
    if (status === 'running') {
      return (
        <div className="flex items-center gap-1.5 text-blue-600">
          <Loader2 className="w-4 h-4 animate-spin" />
          <span className="text-sm font-medium">에이전트 분석 중</span>
          <span className="flex gap-1">
            {[0, 0.2, 0.4].map((d, i) => (
              <span
                key={i}
                className="w-1.5 h-1.5 bg-blue-500 rounded-full animate-bounce"
                style={{ animationDelay: `${d}s` }}
              />
            ))}
          </span>
        </div>
      );
    }
    if (status === 'complete') {
      return (
        <div className="flex items-center gap-1.5 text-green-600">
          <CheckCircle2 className="w-4 h-4" />
          <span className="text-sm font-medium">분석 완료</span>
          {executionTime && (
            <span className="text-xs text-gray-400 flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {executionTime.toFixed(1)}s
            </span>
          )}
        </div>
      );
    }
    if (status === 'error') {
      return (
        <div className="flex items-center gap-1.5 text-red-500">
          <XCircle className="w-4 h-4" />
          <span className="text-sm font-medium">분석 오류</span>
        </div>
      );
    }
    return (
      <div className="flex items-center gap-1.5 text-gray-400">
        <CircleDot className="w-4 h-4" />
        <span className="text-sm font-medium">대기 중</span>
      </div>
    );
  };

  return (
    <div className="bg-white rounded-xl border border-gray-200 shadow-sm overflow-hidden">
      {/* ── 헤더 ──────────────────────────────────────────── */}
      <div className="px-5 py-4 bg-gradient-to-r from-slate-800 to-indigo-900 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="relative">
            <div className="w-9 h-9 rounded-lg bg-indigo-500/30 border border-indigo-400/40 flex items-center justify-center">
              <Bot className="w-5 h-5 text-indigo-200" />
            </div>
            {status === 'running' && (
              <span className="absolute -top-1 -right-1 w-3 h-3 bg-blue-400 rounded-full animate-pulse border-2 border-slate-800" />
            )}
            {status === 'complete' && (
              <span className="absolute -top-1 -right-1 w-3 h-3 bg-green-400 rounded-full border-2 border-slate-800" />
            )}
          </div>
          <div>
            <h3 className="text-white font-bold text-sm flex items-center gap-2">
              EDMOND Agent Control Center
              <span className="text-xs px-1.5 py-0.5 bg-indigo-500/40 text-indigo-200 rounded font-normal">
                Autonomous
              </span>
            </h3>
            <p className="text-indigo-300 text-xs">{currentWeek} · ReAct + Reflexion + POMDP · GPT-4o-mini</p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            onClick={handleRerun}
            disabled={status === 'running'}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs bg-white/10 hover:bg-white/20 text-white rounded-lg transition-colors disabled:opacity-40"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${status === 'running' ? 'animate-spin' : ''}`} />
            재분석
          </button>
          {status === 'complete' && (
            <button
              onClick={handleApply}
              disabled={isApplying || applySuccess}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs rounded-lg font-medium transition-all ${
                applySuccess
                  ? 'bg-green-500 text-white'
                  : 'bg-indigo-500 hover:bg-indigo-400 text-white'
              } disabled:opacity-60`}
            >
              {isApplying ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : applySuccess ? (
                <CheckCircle2 className="w-3.5 h-3.5" />
              ) : (
                <Play className="w-3.5 h-3.5" />
              )}
              {applySuccess ? '적용 완료!' : isApplying ? '적용 중...' : '추천안 적용'}
            </button>
          )}
        </div>
      </div>

      {/* ── 상태 바 ────────────────────────────────────────── */}
      <div className="px-5 py-2.5 border-b border-gray-100 bg-gray-50 flex items-center justify-between">
        <StatusBadge />
        {toolsUsed.length > 0 && (
          <button
            onClick={() => setShowDetails(!showDetails)}
            className="text-xs text-gray-400 hover:text-gray-600 flex items-center gap-1"
          >
            {toolsUsed.length}개 도구 실행
            {showDetails ? <ChevronUp className="w-3 h-3" /> : <ChevronDown className="w-3 h-3" />}
          </button>
        )}
      </div>

      {/* ── 도구 실행 타임라인 (접을 수 있음) ─────────────── */}
      {showDetails && toolsUsed.length > 0 && (
        <div className="px-5 py-3 border-b border-gray-100 bg-gray-50">
          <div className="flex flex-wrap gap-2">
            {toolsUsed.map((tool, i) => {
              const meta = TOOL_META[tool];
              return (
                <div
                  key={`${tool}-${i}`}
                  className="flex items-center gap-1.5 text-xs bg-white border border-gray-200 rounded-full px-2.5 py-1 shadow-sm"
                >
                  <span>{meta?.icon ?? '🔧'}</span>
                  <span className={`font-medium ${meta?.color ?? 'text-gray-600'}`}>
                    {meta?.label ?? tool}
                  </span>
                  <CheckCircle2 className="w-3 h-3 text-green-500" />
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* ── 분석 중 플레이스홀더 ───────────────────────────── */}
      {status === 'running' && (
        <div className="p-6">
          <div className="space-y-3">
            {Object.entries(TOOL_META).map(([key, meta], i) => (
              <div key={key} className="flex items-center gap-3">
                <div
                  className="w-6 h-6 rounded-full flex items-center justify-center text-sm"
                  style={{ animationDelay: `${i * 0.5}s` }}
                >
                  {meta.icon}
                </div>
                <div className="flex-1">
                  <div
                    className="h-2 bg-gray-100 rounded-full overflow-hidden"
                  >
                    <div
                      className="h-full bg-indigo-200 rounded-full animate-pulse"
                      style={{
                        width: `${20 + i * 12}%`,
                        animationDelay: `${i * 0.3}s`,
                        animationDuration: '2s',
                      }}
                    />
                  </div>
                </div>
                <span className={`text-xs ${meta.color} w-28 text-right`}>{meta.label}</span>
              </div>
            ))}
          </div>
          <p className="text-center text-xs text-gray-400 mt-4">
            에이전트가 자율적으로 분석을 수행 중입니다...
          </p>
        </div>
      )}

      {/* ── 분석 결과 ──────────────────────────────────────── */}
      {status === 'complete' && analysis && (
        <div>
          {/* 요약 */}
          {analysis.summary && (
            <div className="px-5 py-4 border-b border-gray-100">
              <div className="flex items-start gap-2">
                <Sparkles className="w-4 h-4 text-indigo-500 mt-0.5 flex-shrink-0" />
                <p className="text-sm text-gray-700 leading-relaxed">{analysis.summary}</p>
              </div>
            </div>
          )}

          {/* 3개 컬럼 */}
          <div className="grid grid-cols-3 divide-x divide-gray-100">
            {/* 핵심 인사이트 */}
            <div className="p-4">
              <button
                onClick={() => setShowInsights(!showInsights)}
                className="w-full flex items-center justify-between mb-3"
              >
                <div className="flex items-center gap-1.5">
                  <Lightbulb className="w-4 h-4 text-amber-500" />
                  <span className="text-xs font-semibold text-gray-700">핵심 인사이트</span>
                  {(analysis.keyInsights?.length ?? 0) > 0 && (
                    <span className="text-xs px-1.5 bg-amber-100 text-amber-700 rounded-full">
                      {analysis.keyInsights!.length}
                    </span>
                  )}
                </div>
                {showInsights ? <ChevronUp className="w-3 h-3 text-gray-400" /> : <ChevronDown className="w-3 h-3 text-gray-400" />}
              </button>
              {showInsights && (
                <ul className="space-y-2">
                  {(analysis.keyInsights ?? []).slice(0, 5).map((insight, i) => (
                    <li key={i} className="flex items-start gap-1.5 text-xs text-gray-600">
                      <TrendingUp className="w-3 h-3 text-blue-400 mt-0.5 flex-shrink-0" />
                      {insight}
                    </li>
                  ))}
                  {(analysis.keyInsights?.length ?? 0) === 0 && (
                    <li className="text-xs text-gray-400">인사이트 없음</li>
                  )}
                </ul>
              )}
            </div>

            {/* 예산 추천 */}
            <div className="p-4">
              <div className="flex items-center gap-1.5 mb-3">
                <DollarSign className="w-4 h-4 text-green-500" />
                <span className="text-xs font-semibold text-gray-700">예산 조정 추천</span>
                {(analysis.budgetRecommendations?.length ?? 0) > 0 && (
                  <span className="text-xs px-1.5 bg-green-100 text-green-700 rounded-full">
                    {analysis.budgetRecommendations!.length}건
                  </span>
                )}
              </div>
              <ul className="space-y-2.5">
                {(analysis.budgetRecommendations ?? []).slice(0, 4).map((rec, i) => (
                  <li key={i} className="text-xs">
                    {rec.fromCampaign && rec.toCampaign ? (
                      <div className="p-2 bg-green-50 rounded-lg border border-green-100">
                        <div className="flex items-center justify-between mb-1">
                          <span className="text-green-700 font-medium">
                            ${(rec.amount ?? 0).toLocaleString()} 이동
                          </span>
                          {rec.expectedROIGain && (
                            <span className="text-green-600 text-[10px]">
                              +{rec.expectedROIGain.toFixed(2)}x ROI
                            </span>
                          )}
                        </div>
                        <p className="text-gray-500 text-[10px] leading-tight">{rec.reasoning}</p>
                      </div>
                    ) : (
                      <div className="text-gray-500 p-2 bg-gray-50 rounded-lg text-[10px] leading-tight">
                        {rec.reasoning ?? '예산 조정 추천'}
                      </div>
                    )}
                  </li>
                ))}
                {(analysis.budgetRecommendations?.length ?? 0) === 0 && (
                  <li className="text-xs text-gray-400">현재 배분이 최적입니다</li>
                )}
              </ul>
            </div>

            {/* 이상 징후 + 리스크 */}
            <div className="p-4">
              <div className="flex items-center gap-1.5 mb-3">
                <AlertTriangle className="w-4 h-4 text-red-400" />
                <span className="text-xs font-semibold text-gray-700">이상 징후 / 리스크</span>
                {(analysis.anomalies?.length ?? 0) > 0 && (
                  <span className="text-xs px-1.5 bg-red-100 text-red-600 rounded-full">
                    {analysis.anomalies!.length}건
                  </span>
                )}
              </div>
              <ul className="space-y-2">
                {(analysis.anomalies ?? []).slice(0, 3).map((a, i) => (
                  <li key={i} className="flex items-start gap-1.5 text-xs text-red-600 bg-red-50 rounded p-2">
                    <AlertTriangle className="w-3 h-3 mt-0.5 flex-shrink-0" />
                    {a}
                  </li>
                ))}
                {(analysis.riskySegments ?? []).slice(0, 2).map((r, i) => (
                  <li key={`risk-${i}`} className="flex items-start gap-1.5 text-xs text-orange-600 bg-orange-50 rounded p-2">
                    <AlertTriangle className="w-3 h-3 mt-0.5 flex-shrink-0" />
                    <span>
                      <span className="font-medium">[{r.risk.toUpperCase()}]</span> {r.reason}
                    </span>
                  </li>
                ))}
                {(analysis.anomalies?.length ?? 0) === 0 && (
                  <li className="text-xs text-gray-400 flex items-center gap-1.5">
                    <CheckCircle2 className="w-3 h-3 text-green-400" />
                    이상 없음
                  </li>
                )}
              </ul>
            </div>
          </div>

          {/* ── POMDP 신념 상태 + Reflexion 품질 패널 ────────── */}
          {(analysis.agentMeta?.beliefState || analysis.agentMeta?.avgQualityScore !== undefined) && (
            <div className="px-5 py-3 border-t border-gray-100 bg-slate-50 space-y-2">
              <div className="flex items-center justify-between">
                <span className="text-[10px] font-semibold text-slate-500 uppercase tracking-wide">Agent Intelligence Layer</span>
                <div className="flex items-center gap-2">
                  {/* POMDP 최적 기간 */}
                  {analysis.agentMeta?.optimalPeriod !== undefined && (
                    <span className="text-[10px] px-2 py-0.5 rounded-full font-medium bg-indigo-100 text-indigo-700" title={analysis.agentMeta.periodReasoning}>
                      🧭 POMDP 기간: {analysis.agentMeta.optimalPeriod}주
                      {analysis.agentMeta.periodConfidence !== undefined && (
                        <> (신뢰 {(analysis.agentMeta.periodConfidence * 100).toFixed(0)}%)</>
                      )}
                    </span>
                  )}
                  {/* Reflexion 평균 품질 */}
                  {analysis.agentMeta?.avgQualityScore !== undefined && (
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                        analysis.agentMeta.avgQualityScore >= 0.75
                          ? 'bg-green-100 text-green-700'
                          : analysis.agentMeta.avgQualityScore >= 0.5
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-red-100 text-red-600'
                      }`}
                    >
                      Reflexion 품질 {(analysis.agentMeta.avgQualityScore * 100).toFixed(0)}%
                    </span>
                  )}
                  {/* POMDP 불확실성 */}
                  {analysis.agentMeta?.uncertaintyLevel && (
                    <span
                      className={`text-[10px] px-2 py-0.5 rounded-full font-medium ${
                        analysis.agentMeta.uncertaintyLevel === 'LOW'
                          ? 'bg-blue-100 text-blue-700'
                          : analysis.agentMeta.uncertaintyLevel === 'MEDIUM'
                          ? 'bg-amber-100 text-amber-700'
                          : 'bg-red-100 text-red-600'
                      }`}
                    >
                      신념 불확실성: {analysis.agentMeta.uncertaintyLevel}
                    </span>
                  )}
                </div>
              </div>

              {/* Reflexion 반성 노트 */}
              {(analysis.agentMeta?.reflections ?? []).length > 0 && (
                <div className="space-y-1">
                  {analysis.agentMeta!.reflections!.slice(0, 3).map((ref, i) => (
                    <div key={i} className="text-[10px] text-slate-600 bg-white border border-slate-200 rounded px-2.5 py-1.5 leading-relaxed">
                      💭 {ref}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 적용 CTA */}
          <div className="px-5 py-3 border-t border-gray-100 bg-gradient-to-r from-indigo-50 to-purple-50 flex items-center justify-between">
            <p className="text-xs text-indigo-600 flex items-center gap-1.5">
              <Zap className="w-3.5 h-3.5" />
              에이전트의 추천 예산을 적용하면 최적화된 배분으로 실행됩니다
            </p>
            <button
              onClick={handleApply}
              disabled={isApplying || applySuccess}
              className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
                applySuccess
                  ? 'bg-green-500 text-white'
                  : 'bg-indigo-600 hover:bg-indigo-700 text-white'
              } disabled:opacity-60 shadow-sm`}
            >
              {isApplying ? (
                <><Loader2 className="w-4 h-4 animate-spin" /> 적용 중...</>
              ) : applySuccess ? (
                <><CheckCircle2 className="w-4 h-4" /> 예산 적용 완료!</>
              ) : (
                <><Play className="w-4 h-4" /> 추천안 한 번에 적용</>
              )}
            </button>
          </div>
        </div>
      )}

      {/* 오류 상태 */}
      {status === 'error' && (
        <div className="p-5 text-center">
          <XCircle className="w-8 h-8 text-red-400 mx-auto mb-2" />
          <p className="text-sm text-gray-600 mb-3">에이전트 분석 중 오류가 발생했습니다</p>
          <button
            onClick={handleRerun}
            className="px-4 py-2 bg-red-50 text-red-600 rounded-lg text-sm hover:bg-red-100 transition-colors"
          >
            다시 시도
          </button>
        </div>
      )}

      {/* 생성 시각 */}
      {agentData?.runAt && status === 'complete' && (
        <div className="px-5 py-2 border-t border-gray-100 text-right">
          <span className="text-[10px] text-gray-400">
            마지막 분석: {new Date(agentData.runAt).toLocaleString('ko-KR')}
          </span>
        </div>
      )}
    </div>
  );
}
