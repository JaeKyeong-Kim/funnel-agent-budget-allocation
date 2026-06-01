import { useState, useMemo } from 'react';
import { TrendingUp, DollarSign, Target, Sparkles, ArrowRight, Calendar, Newspaper, Gift, ChevronDown, ChevronUp, AlertCircle, FileText, Zap, BarChart2 } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from 'recharts';
import { CampaignData, ForecastedWeekData, ScenarioReview } from '../types';
import { PaginationControls } from './TableControls';

interface Props {
  weeklyDataStore: Record<string, CampaignData[]>;
  currentWeek: string;
  weekPeriod: number;
  scenarioReview?: ScenarioReview;
  llmForwardLook?: string;
  scenarioInsights?: any[];
  referencedTrends?: any[];
  /** W+1 (다음 주차) 예측 결과 — 없으면 로딩 중 표시 */
  forecastedNextWeek?: ForecastedWeekData;
}

const COLORS = ['#3b82f6', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981', '#06b6d4'];
const PAGE_SIZE = 10;
const KEY_CHANGES_PAGE_SIZE = 5;

// ─── 헬퍼 ────────────────────────────────────────────────────────────────────

function fmtUSD(v: number) {
  return '$' + v.toLocaleString(undefined, { maximumFractionDigits: 0 });
}

function fmtPct(v: number, digits = 1) {
  return (v >= 0 ? '+' : '') + v.toFixed(digits) + '%';
}

// ─── 컴포넌트 ─────────────────────────────────────────────────────────────────

export function WeekComparison({
  weeklyDataStore,
  currentWeek,
  weekPeriod = 1,
  scenarioReview,
  llmForwardLook,
  scenarioInsights = [],
  referencedTrends = [],
  forecastedNextWeek,
}: Props) {
  const [showTrends, setShowTrends] = useState(true);
  const [showHindsight, setShowHindsight] = useState(false);
  const [page, setPage] = useState(1);
  const [keyChangesPage, setKeyChangesPage] = useState(1);

  // ── W43 실제 데이터 (현재 주차) ──────────────────────────────────────────
  const cacheKey = `${currentWeek}-p${weekPeriod}`;
  const currentData = weeklyDataStore[cacheKey] || [];

  const currentTotals = useMemo(() => ({
    spend: currentData.reduce((s, r) => s + r.spend, 0),
    conversionValue: currentData.reduce((s, r) => s + r.conversionValue, 0),
    recommendedSpend: currentData.reduce((s, r) => s + r.recommendedSpend, 0),
  }), [currentData]);

  const currentROI = currentTotals.spend > 0
    ? (currentTotals.conversionValue - currentTotals.spend) / currentTotals.spend
    : 0;
  const w43OptROI = currentTotals.recommendedSpend > 0
    ? (currentTotals.conversionValue * 1.05 - currentTotals.recommendedSpend) / currentTotals.recommendedSpend
    : 0;

  // ── W44 예측 데이터 ──────────────────────────────────────────────────────
  const w44Campaigns = forecastedNextWeek?.campaigns ?? [];
  const w44Meta = forecastedNextWeek?.metadata;
  const w44TargetWeek = forecastedNextWeek?.targetWeek ?? '—';

  const w44Totals = useMemo(() => {
    if (!w44Campaigns.length) return null;
    const spend = w44Campaigns.reduce((s, c) => s + (c.recommendedSpend || c.spend), 0);
    const revenue = w44Campaigns.reduce((s, c) => s + c.conversionValue, 0);
    const avgROI = w44Campaigns.reduce((s, c) => s + (c.predictedROI ?? c.roi), 0) / w44Campaigns.length;
    return { spend, revenue, avgROI };
  }, [w44Campaigns]);

  // W44 vs W43 델타
  const deltaSpend = w44Totals ? w44Totals.spend - currentTotals.spend : 0;
  const deltaRevenue = w44Totals ? w44Totals.revenue - currentTotals.conversionValue : 0;
  const deltaROIPct = w44Totals && currentROI !== 0
    ? ((w44Totals.avgROI - currentROI) / Math.abs(currentROI)) * 100
    : 0;
  const avgConfidence = w44Meta?.avgConfidence ?? 0;

  // ── W44 채널 분석 ─────────────────────────────────────────────────────────
  const w44ChannelData = useMemo(() => {
    const acc: Record<string, { forecast: number; recommended: number; campaigns: number }> = {};
    for (const c of w44Campaigns) {
      if (!acc[c.channel]) acc[c.channel] = { forecast: 0, recommended: 0, campaigns: 0 };
      acc[c.channel].forecast += c.spend;
      acc[c.channel].recommended += c.recommendedSpend || c.spend;
      acc[c.channel].campaigns += 1;
    }
    return acc;
  }, [w44Campaigns]);

  const topW44Channels = Object.entries(w44ChannelData)
    .map(([channel, d]) => ({
      channel,
      forecast: d.forecast,
      recommended: d.recommended,
      change: d.recommended - d.forecast,
      changePercent: d.forecast > 0 ? ((d.recommended - d.forecast) / d.forecast) * 100 : 0,
      campaigns: d.campaigns,
    }))
    .sort((a, b) => b.recommended - a.recommended)
    .slice(0, 6);

  // ── W44 주요 캠페인 변경 ─────────────────────────────────────────────────
  const w44CampaignChanges = [...w44Campaigns]
    .filter(c => Math.abs(c.recommendedChange ?? 0) > 3)
    .sort((a, b) => Math.abs(b.recommendedChange ?? 0) - Math.abs(a.recommendedChange ?? 0));

  // ── 트렌드 ────────────────────────────────────────────────────────────────
  const displayTrends = referencedTrends.length > 0
    ? referencedTrends.map(t => ({
        ...t,
        icon: t.type === 'seasonal' ? Gift : t.type === 'news' ? Newspaper : TrendingUp,
      }))
    : [{ type: 'info', title: '시장 트렌드 분석 중', description: '이번 주 마케팅 인사이트를 로딩 중입니다.', icon: TrendingUp, relevance: 0.5 }];

  // ── W43 사후 검증(Hindsight) 데이터 ─────────────────────────────────────
  const hindsightChannels = useMemo(() => {
    const acc: Record<string, { actual: number; optimized: number }> = {};
    for (const c of currentData) {
      if (!acc[c.channel]) acc[c.channel] = { actual: 0, optimized: 0 };
      acc[c.channel].actual += c.spend;
      acc[c.channel].optimized += c.recommendedSpend;
    }
    return acc;
  }, [currentData]);

  // ─────────────────────────────────────────────────────────────────────────

  return (
    <div className="space-y-6">

      {/* ── Hero: W44 예측 예산 계획 ─────────────────────────────────────── */}
      <div className="bg-gradient-to-br from-indigo-600 via-purple-600 to-pink-600 rounded-2xl shadow-2xl p-8 text-white">
        <div className="flex items-center gap-3 mb-2">
          <Sparkles className="w-8 h-8" />
          <div>
            <h2 className="text-3xl font-bold">
              {w44TargetWeek} 예산 계획 (W+1 예측)
            </h2>
            <p className="text-purple-200 text-sm mt-0.5">
              {currentWeek} 실적 기반 · 예측 모델 + 최적화 추천
            </p>
          </div>
          {!forecastedNextWeek && (
            <span className="ml-auto px-3 py-1 bg-yellow-400/30 border border-yellow-300/50 rounded-full text-yellow-200 text-xs animate-pulse">
              ⏳ W+1 예측 로딩 중…
            </span>
          )}
          {forecastedNextWeek && (
            <div className="ml-auto flex flex-col items-end gap-1">
              <span className="px-3 py-1 bg-emerald-400/30 border border-emerald-300/50 rounded-full text-emerald-200 text-xs font-semibold">
                ✅ 예측 완료
              </span>
              <span className="text-xs text-purple-200">
                신뢰도 {(avgConfidence * 100).toFixed(0)}% · {w44Meta?.basedOnWeeks?.length ?? '?'}주 참고
              </span>
            </div>
          )}
        </div>

        <p className="text-purple-100 text-sm mb-8">
          과거 트렌드 · 계절성 · 시장 인사이트를 반영한 <strong>{w44TargetWeek}</strong> 최적 예산 배분 추천
        </p>

        {/* 핵심 지표 그리드 */}
        {w44Totals ? (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
            {/* 추천 예산 */}
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
              <div className="flex items-center gap-2 mb-2">
                <DollarSign className="w-5 h-5 text-emerald-300" />
                <span className="text-sm text-purple-100">{w44TargetWeek} 추천 예산</span>
              </div>
              <div className="text-3xl font-bold mb-2">{fmtUSD(w44Totals.spend)}</div>
              <div className={`flex items-center gap-1 text-sm ${deltaSpend >= 0 ? 'text-amber-300' : 'text-emerald-300'}`}>
                <ArrowRight className="w-4 h-4" />
                {fmtUSD(Math.abs(deltaSpend))} {deltaSpend >= 0 ? '증가' : '절감'} vs {currentWeek}
              </div>
            </div>

            {/* 예측 ROI */}
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
              <div className="flex items-center gap-2 mb-2">
                <TrendingUp className="w-5 h-5 text-emerald-300" />
                <span className="text-sm text-purple-100">예측 ROI</span>
              </div>
              <div className="text-3xl font-bold mb-2">{w44Totals.avgROI.toFixed(2)}x</div>
              <div className={`flex items-center gap-1 text-sm ${deltaROIPct >= 0 ? 'text-emerald-300' : 'text-red-300'}`}>
                <TrendingUp className="w-4 h-4" />
                {fmtPct(deltaROIPct)} vs {currentWeek} 실적
              </div>
            </div>

            {/* 예상 매출 */}
            <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
              <div className="flex items-center gap-2 mb-2">
                <Target className="w-5 h-5 text-emerald-300" />
                <span className="text-sm text-purple-100">예상 전환 매출</span>
              </div>
              <div className="text-3xl font-bold mb-2">{fmtUSD(w44Totals.revenue)}</div>
              <div className={`text-sm ${deltaRevenue >= 0 ? 'text-emerald-300' : 'text-red-300'}`}>
                {fmtUSD(Math.abs(deltaRevenue))} {deltaRevenue >= 0 ? '증가' : '감소'} 예상
              </div>
            </div>
          </div>
        ) : (
          /* 로딩 상태 플레이스홀더 */
          <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
            {[1, 2, 3].map(i => (
              <div key={i} className="bg-white/10 rounded-xl p-6 border border-white/20 animate-pulse">
                <div className="h-4 bg-white/20 rounded mb-3 w-2/3" />
                <div className="h-8 bg-white/20 rounded mb-2" />
                <div className="h-3 bg-white/20 rounded w-1/2" />
              </div>
            ))}
          </div>
        )}

        {/* 시장 컨텍스트 */}
        <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
          <h3 className="text-lg font-semibold mb-4 flex items-center gap-2">
            <Calendar className="w-5 h-5" />
            💡 시장 컨텍스트 & 근거
          </h3>
          <button
            onClick={() => setShowTrends(!showTrends)}
            className="w-full mb-4 p-3 bg-white/10 hover:bg-white/20 rounded-lg transition-colors flex items-center justify-between"
          >
            <span className="text-sm font-medium flex items-center gap-2">
              <Newspaper className="w-4 h-4" />
              트렌드 · 뉴스 · 시즌 정보 ({displayTrends.length}건)
            </span>
            {showTrends ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
          </button>
          {showTrends && (
            <div className="space-y-3 mb-4">
              {displayTrends.map((trend, idx) => {
                const Icon = trend.icon || Newspaper;
                return (
                  <div key={idx} className="bg-white/5 rounded-lg p-4 border border-white/10">
                    <div className="flex items-start gap-3">
                      <Icon className="w-5 h-5 text-purple-200 flex-shrink-0 mt-0.5" />
                      <div>
                        <span className="text-xs font-semibold text-purple-200 uppercase">{trend.type} · {(trend.relevance * 100).toFixed(0)}% 연관</span>
                        <h4 className="font-semibold text-white mb-1">{trend.title}</h4>
                        <p className="text-sm text-purple-100">{trend.description}</p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
          {llmForwardLook && (
            <div className="mt-2 p-4 bg-white/10 rounded-lg text-sm text-purple-50 leading-relaxed">
              <span className="font-semibold text-emerald-300">🔮 AI 전망: </span>{llmForwardLook}
            </div>
          )}
        </div>
      </div>

      {/* ── W44 채널별 예산 배분 ───────────────────────────────────────────── */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-xl font-bold text-gray-900 mb-1 flex items-center gap-2">
          <DollarSign className="w-5 h-5 text-indigo-600" />
          {w44TargetWeek} 채널별 예산 배분
        </h3>
        <p className="text-gray-500 text-sm mb-6">
          예측 모델 + 최적화 기반 W+1 채널 추천 배분 ({w44Campaigns.length}개 캠페인)
        </p>

        {w44Campaigns.length > 0 ? (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={topW44Channels.map(ch => ({ name: ch.channel, value: ch.recommended }))}
                  cx="50%" cy="50%"
                  labelLine={false}
                  label={({ name, percent }) => `${name} ${(percent * 100).toFixed(0)}%`}
                  outerRadius={100}
                  dataKey="value"
                >
                  {topW44Channels.map((_, i) => (
                    <Cell key={i} fill={COLORS[i % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip formatter={(v: number) => fmtUSD(v)} />
              </PieChart>
            </ResponsiveContainer>
            <div>
              <h4 className="font-semibold text-gray-900 mb-3">채널 상세</h4>
              <div className="space-y-3">
                {topW44Channels.map((ch, i) => (
                  <div key={ch.channel} className="flex items-center justify-between p-3 bg-gray-50 rounded border border-gray-200">
                    <div className="flex items-center gap-3">
                      <div className="w-4 h-4 rounded" style={{ backgroundColor: COLORS[i % COLORS.length] }} />
                      <div>
                        <span className="text-gray-900 font-medium">{ch.channel}</span>
                        <span className="ml-2 text-xs text-gray-400">{ch.campaigns}개 캠페인</span>
                      </div>
                    </div>
                    <div className="text-right">
                      <p className="text-gray-900 font-semibold">{fmtUSD(ch.recommended)}</p>
                      <p className={`text-xs ${ch.changePercent >= 0 ? 'text-emerald-600' : 'text-orange-600'}`}>
                        예측 대비 {fmtPct(ch.changePercent)} 조정
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        ) : (
          <div className="text-center py-12 text-gray-400">
            <Zap className="w-10 h-10 mx-auto mb-3 opacity-40" />
            <p>W+1 예측 데이터를 불러오는 중입니다…</p>
          </div>
        )}
      </div>

      {/* ── W44 주요 캠페인 변동 ───────────────────────────────────────────── */}
      {w44CampaignChanges.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <h3 className="text-xl font-bold text-gray-900 mb-1 flex items-center gap-2">
            <AlertCircle className="w-5 h-5 text-amber-600" />
            {w44TargetWeek} 주요 예산 조정 (±10% 이상)
          </h3>
          <p className="text-gray-500 text-sm mb-6">
            예측 기준 대비 최적화 조정이 큰 캠페인
          </p>
          <div className="space-y-3">
            {w44CampaignChanges
              .filter(c => Math.abs(c.recommendedChange ?? 0) >= 10)
              .slice((keyChangesPage - 1) * KEY_CHANGES_PAGE_SIZE, keyChangesPage * KEY_CHANGES_PAGE_SIZE)
              .map(c => {
                const up = (c.recommendedChange ?? 0) >= 0;
                return (
                  <div key={c.id} className={`p-4 rounded-lg border-2 ${up ? 'bg-green-50 border-green-300' : 'bg-red-50 border-red-300'}`}>
                    <div className="flex items-center justify-between">
                      <div className="flex-1">
                        <div className="font-semibold text-gray-900">{c.campaign}</div>
                        <div className="text-xs text-gray-500 mt-0.5">{c.segment} · {c.channel} · {c.region}</div>
                        {c.forecastConfidence !== undefined && (
                          <div className="text-xs text-indigo-500 mt-0.5">신뢰도 {(c.forecastConfidence * 100).toFixed(0)}%</div>
                        )}
                      </div>
                      <div className="flex items-center gap-4">
                        <div className="text-right">
                          <div className="text-xs text-gray-500">예측 기준</div>
                          <div className="text-sm font-semibold text-gray-700">{fmtUSD(c.spend)}</div>
                        </div>
                        <ArrowRight className={`w-5 h-5 ${up ? 'text-green-600' : 'text-red-600'}`} />
                        <div className="text-right">
                          <div className="text-xs text-gray-500">추천 배분</div>
                          <div className="text-sm font-semibold text-gray-900">{fmtUSD(c.recommendedSpend)}</div>
                        </div>
                        <div className={`px-3 py-2 rounded-full font-bold text-sm ${up ? 'bg-green-200 text-green-800' : 'bg-red-200 text-red-800'}`}>
                          {up ? '+' : ''}{(c.recommendedChange ?? 0).toFixed(1)}%
                        </div>
                      </div>
                    </div>
                  </div>
                );
              })}
          </div>
          <PaginationControls
            currentPage={keyChangesPage}
            totalPages={Math.ceil(w44CampaignChanges.filter(c => Math.abs(c.recommendedChange ?? 0) >= 10).length / KEY_CHANGES_PAGE_SIZE)}
            onPageChange={setKeyChangesPage}
          />
        </div>
      )}

      {/* ── W44 전체 캠페인 목록 ──────────────────────────────────────────── */}
      {w44CampaignChanges.length > 0 && (
        <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
          <h3 className="text-xl font-bold text-gray-900 mb-1 flex items-center gap-2">
            <Target className="w-5 h-5 text-purple-600" />
            전체 캠페인별 {w44TargetWeek} 추천 배분 ({w44CampaignChanges.length}개)
          </h3>
          <p className="text-gray-500 text-sm mb-6">변동 규모 순 정렬 · 예측 신뢰도 포함</p>
          <div className="space-y-4">
            {w44CampaignChanges.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE).map((c, idx) => {
              const up = (c.recommendedChange ?? 0) >= 0;
              return (
                <div key={c.id} className="flex items-center gap-4 p-4 rounded-lg border border-gray-200 hover:border-purple-300 transition-colors">
                  <div className="w-8 h-8 rounded-full bg-purple-100 text-purple-700 font-bold flex items-center justify-center text-sm flex-shrink-0">
                    {(page - 1) * PAGE_SIZE + idx + 1}
                  </div>
                  <div className="flex-1 min-w-0">
                    <div className="font-semibold text-gray-900 truncate">{c.campaign}</div>
                    <div className="text-xs text-gray-500">{c.segment} · {c.channel} · {c.region}</div>
                    {c.forecastConfidence !== undefined && (
                      <div className="flex items-center gap-1 mt-0.5">
                        <div className="h-1.5 rounded-full bg-gray-200 w-20">
                          <div
                            className="h-1.5 rounded-full bg-indigo-400"
                            style={{ width: `${(c.forecastConfidence * 100).toFixed(0)}%` }}
                          />
                        </div>
                        <span className="text-xs text-indigo-500">{(c.forecastConfidence * 100).toFixed(0)}% 신뢰</span>
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-4">
                    <div className="text-right">
                      <div className="text-xs text-gray-500">예측 기준</div>
                      <div className="font-semibold text-gray-900">{fmtUSD(c.spend)}</div>
                    </div>
                    <ArrowRight className={`w-5 h-5 ${up ? 'text-green-500' : 'text-orange-500'}`} />
                    <div className="text-right">
                      <div className="text-xs text-gray-500">추천 배분</div>
                      <div className="font-semibold text-purple-600">{fmtUSD(c.recommendedSpend)}</div>
                    </div>
                    <div className={`px-3 py-1 rounded-full text-sm font-semibold ${up ? 'bg-green-100 text-green-700' : 'bg-orange-100 text-orange-700'}`}>
                      {up ? '+' : ''}{(c.recommendedChange ?? 0).toFixed(1)}%
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
          <PaginationControls
            currentPage={page}
            totalPages={Math.max(1, Math.ceil(w44CampaignChanges.length / PAGE_SIZE))}
            onPageChange={setPage}
          />
        </div>
      )}

      {/* ── 적용 제약 조건 요약 ──────────────────────────────────────────────── */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-xl font-bold text-gray-900 mb-4 flex items-center gap-2">
          <FileText className="w-5 h-5 text-blue-600" />
          예산 제약 & 최적화 기준
        </h3>
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {[
            { label: '{w44TargetWeek} 추천 예산', value: w44Totals ? fmtUSD(w44Totals.spend) : '—', color: 'blue' },
            { label: '캠페인 수', value: `${w44Campaigns.length}개`, color: 'purple' },
            { label: '예측 채널', value: `${Object.keys(w44ChannelData).length}개`, color: 'green' },
            { label: '평균 예측 신뢰도', value: `${(avgConfidence * 100).toFixed(0)}%`, color: 'amber' },
          ].map(({ label, value, color }) => (
            <div key={label} className={`p-4 bg-${color}-50 rounded-lg border border-${color}-200`}>
              <div className={`text-sm text-${color}-700 mb-1`}>{label.replace('{w44TargetWeek}', w44TargetWeek)}</div>
              <div className={`text-lg font-bold text-${color}-900`}>{value}</div>
            </div>
          ))}
        </div>
      </div>

      {/* ── W43 사후 검증 (성능 검증용, 접혀 있음) ───────────────────────── */}
      <div className="bg-gray-50 rounded-xl border border-gray-200 overflow-hidden">
        <button
          onClick={() => setShowHindsight(!showHindsight)}
          className="w-full px-6 py-4 flex items-center justify-between text-left hover:bg-gray-100 transition-colors"
        >
          <div className="flex items-center gap-3">
            <BarChart2 className="w-5 h-5 text-gray-500" />
            <div>
              <span className="font-semibold text-gray-700">{currentWeek} 성능 검증 (In-Sample Hindsight)</span>
              <p className="text-xs text-gray-400 mt-0.5">
                실제 집행 vs 사후 최적 비교 — 모델 성능 검증 전용 (실시장 적용 X)
              </p>
            </div>
          </div>
          {showHindsight ? <ChevronUp className="w-5 h-5 text-gray-400" /> : <ChevronDown className="w-5 h-5 text-gray-400" />}
        </button>

        {showHindsight && (
          <div className="px-6 pb-6">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <div className="text-xs text-gray-500 mb-1">실제 집행 예산</div>
                <div className="font-bold text-gray-900">{fmtUSD(currentTotals.spend)}</div>
              </div>
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <div className="text-xs text-gray-500 mb-1">사후 최적 예산</div>
                <div className="font-bold text-indigo-700">{fmtUSD(currentTotals.recommendedSpend)}</div>
              </div>
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <div className="text-xs text-gray-500 mb-1">실제 ROI</div>
                <div className="font-bold text-gray-900">{currentROI.toFixed(3)}x</div>
              </div>
              <div className="bg-white p-4 rounded-lg border border-gray-200">
                <div className="text-xs text-gray-500 mb-1">사후 최적 ROI (추정)</div>
                <div className="font-bold text-emerald-700">{w43OptROI.toFixed(3)}x</div>
              </div>
            </div>
            <div className="space-y-2">
              {Object.entries(hindsightChannels).map(([ch, d]) => (
                <div key={ch} className="flex items-center gap-3 p-3 bg-white rounded border border-gray-200">
                  <span className="w-28 text-sm font-medium text-gray-700 flex-shrink-0">{ch}</span>
                  <div className="flex-1 text-sm text-gray-600">
                    실제 {fmtUSD(d.actual)}
                    <ArrowRight className="inline w-3 h-3 mx-1" />
                    사후 최적 {fmtUSD(d.optimized)}
                  </div>
                  <span className={`text-xs font-semibold ${d.optimized >= d.actual ? 'text-emerald-600' : 'text-orange-600'}`}>
                    {fmtPct(d.actual > 0 ? ((d.optimized - d.actual) / d.actual) * 100 : 0)}
                  </span>
                </div>
              ))}
            </div>
            <p className="mt-4 text-xs text-gray-400 text-center">
              * 이 섹션은 모델 검증용입니다. 실제 {currentWeek} 대상이 아니며, {w44TargetWeek} 예측 결과는 위 섹션을 참고하세요.
            </p>
          </div>
        )}
      </div>

      {/* ── 시나리오 검토 (있을 경우) ─────────────────────────────────────── */}
      {scenarioReview && scenarioReview.plans.length > 0 && (
        <div className="bg-gray-50 rounded-xl border border-gray-200 p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">📊 시나리오 비교 (검증용)</h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
            {scenarioReview.plans.map((plan, idx) => (
              <div key={idx} className="bg-white p-3 rounded-lg border border-gray-200">
                <div className="text-gray-500 mb-1">{plan.label}</div>
                <div className="font-semibold text-gray-900">{fmtUSD(plan.spend)}</div>
                <div className="text-xs text-gray-400 mt-1">ROI: {plan.roi.toFixed(2)}x</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}


