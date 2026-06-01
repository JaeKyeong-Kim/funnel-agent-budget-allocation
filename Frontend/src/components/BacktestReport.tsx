/**
 * BacktestReport — 97주 예산 최적화 백테스팅 리포트
 *
 * ML 예측 + 예산 최적화를 각 주차에 적용했을 때
 * 실제 집행 대비 얼마나 개선될 수 있었는지 시뮬레이션 결과를 보여줍니다.
 */
import { useState, useEffect, useCallback } from 'react';
import {
  BarChart, Bar, LineChart, Line, XAxis, YAxis, CartesianGrid,
  Tooltip, Legend, ResponsiveContainer, ReferenceLine,
} from 'recharts';
import {
  Activity, TrendingUp, TrendingDown, AlertCircle,
  Play, RefreshCw, CheckCircle, Clock, BarChart2,
} from 'lucide-react';

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  `${window.location.protocol}//${window.location.hostname}:8000/api`;

// ─── 타입 정의 ────────────────────────────────────────────────────────────────

interface WeekResult {
  week: string;
  campaignCount: number;
  actualSpend: number;
  actualRevenue: number;
  actualROI: number;
  actualROAS: number;
  optimizedSpend: number;
  expectedRevenue: number;
  expectedROI: number;
  expectedROAS: number;
  revenueDeltaAbs: number;
  revenueDeltaPct: number;
  roiDelta: number;
  improved: boolean;
}

interface BacktestSummary {
  totalWeeks: number;
  avgRevenueDeltaPct: number;
  medianRevenueDeltaPct: number;
  totalActualRevenue: number;
  totalExpectedRevenue: number;
  totalRevenueDelta: number;
  weeksImproved: number;
  weeksImprovedPct: number;
  bestWeek: string;
  bestWeekImprovement: number;
  worstWeek: string;
  worstWeekImprovement: number;
  avgActualROI: number;
  avgOptimizedROI: number;
  avgROIImprovement: number;
  avgActualROAS: number;
  avgOptimizedROAS: number;
  roasDeltaPct: number;
}

interface BacktestResults {
  weeks: WeekResult[];
  summary: BacktestSummary;
}

// ─── 유틸 ─────────────────────────────────────────────────────────────────────

const fmt = (n: number, decimals = 0) =>
  n.toLocaleString('en-US', { minimumFractionDigits: decimals, maximumFractionDigits: decimals });

const fmtPct = (n: number) => `${n >= 0 ? '+' : ''}${n.toFixed(1)}%`;

const fmtDollar = (n: number) => `$${fmt(Math.abs(n))}`;

// ─── 컴포넌트 ─────────────────────────────────────────────────────────────────

export function BacktestReport() {
  const [status, setStatus] = useState<'idle' | 'running' | 'complete' | 'error'>('idle');
  const [results, setResults] = useState<BacktestResults | null>(null);
  const [startedAt, setStartedAt] = useState<string | null>(null);
  const [pollInterval, setPollInterval] = useState<number | null>(null);
  const [chartView, setChartView] = useState<'revenue' | 'roi' | 'delta'>('delta');
  const [sortBy, setSortBy] = useState<'week' | 'improvement'>('week');
  const [page, setPage] = useState(0);
  const PAGE_SIZE = 20;

  // ── 상태 폴링 ────────────────────────────────────────────────────────────────
  const pollStatus = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/backtest/status`);
      if (!res.ok) return;
      const data = await res.json();
      setStatus(data.status);
      if (data.startedAt) setStartedAt(data.startedAt);
      if (data.status === 'complete' && data.results) {
        setResults(data.results);
        setPollInterval(null);
      }
      if (data.status === 'error') {
        setPollInterval(null);
      }
    } catch {
      // silent
    }
  }, []);

  useEffect(() => {
    // 마운트 시 기존 결과 확인
    pollStatus();
  }, [pollStatus]);

  useEffect(() => {
    if (pollInterval == null) return;
    const id = setInterval(pollStatus, pollInterval);
    return () => clearInterval(id);
  }, [pollInterval, pollStatus]);

  // ── 백테스트 시작 ─────────────────────────────────────────────────────────
  const startBacktest = async () => {
    try {
      const res = await fetch(`${API_BASE}/backtest`, { method: 'POST' });
      if (!res.ok) throw new Error(await res.text());
      setStatus('running');
      setResults(null);
      setPollInterval(3000); // 3초마다 폴링
    } catch (err) {
      console.error(err);
      setStatus('error');
    }
  };

  // ── 차트 데이터 준비 ──────────────────────────────────────────────────────
  const chartData = results?.weeks.map((w) => ({
    week: w.week.replace('2024-', '').replace('2025-', "'25 "),
    actualRevenue: Math.round(w.actualRevenue),
    expectedRevenue: Math.round(w.expectedRevenue),
    actualROI: Number((w.actualROI * 100).toFixed(1)),
    expectedROI: Number((w.expectedROI * 100).toFixed(1)),
    delta: Number(w.revenueDeltaPct.toFixed(1)),
    improved: w.improved,
  })) || [];

  // ── 테이블 데이터 ─────────────────────────────────────────────────────────
  const tableData = results
    ? [...results.weeks].sort((a, b) =>
        sortBy === 'week'
          ? a.week.localeCompare(b.week)
          : b.revenueDeltaPct - a.revenueDeltaPct
      )
    : [];

  const pagedData = tableData.slice(page * PAGE_SIZE, (page + 1) * PAGE_SIZE);
  const totalPages = Math.ceil(tableData.length / PAGE_SIZE);

  const summary = results?.summary;

  // ── 상태별 UI ─────────────────────────────────────────────────────────────

  const renderStatusBadge = () => {
    if (status === 'idle')
      return <span className="px-2 py-1 bg-gray-100 text-gray-600 text-xs rounded-full">미실행</span>;
    if (status === 'running')
      return (
        <span className="flex items-center gap-1 px-2 py-1 bg-blue-100 text-blue-700 text-xs rounded-full">
          <RefreshCw className="w-3 h-3 animate-spin" /> 실행 중
        </span>
      );
    if (status === 'complete')
      return <span className="flex items-center gap-1 px-2 py-1 bg-green-100 text-green-700 text-xs rounded-full"><CheckCircle className="w-3 h-3" /> 완료</span>;
    return <span className="px-2 py-1 bg-red-100 text-red-700 text-xs rounded-full">오류</span>;
  };

  return (
    <div className="space-y-6">
      {/* ── 헤더 ─────────────────────────────────────────────────────────────── */}
      <div className="p-5 bg-gradient-to-r from-violet-600 to-indigo-600 rounded-xl text-white">
        <div className="flex items-center justify-between flex-wrap gap-4">
          <div className="flex items-center gap-3">
            <BarChart2 className="w-9 h-9 opacity-90" />
            <div>
              <h2 className="font-bold text-lg">97주 백테스팅 분석</h2>
              <p className="text-violet-200 text-sm">
                각 주차에 ML 예측 + 예산 최적화를 적용했을 때의 기대 개선 효과
              </p>
            </div>
          </div>
          <div className="flex items-center gap-3">
            {renderStatusBadge()}
            {startedAt && status === 'complete' && (
              <span className="text-violet-300 text-xs flex items-center gap-1">
                <Clock className="w-3 h-3" />
                {new Date(startedAt).toLocaleTimeString('ko-KR')}
              </span>
            )}
            <button
              onClick={startBacktest}
              disabled={status === 'running'}
              className="flex items-center gap-2 px-4 py-2 bg-white/20 hover:bg-white/30 disabled:opacity-50 rounded-lg text-sm font-medium transition-colors"
            >
              {status === 'running' ? (
                <><RefreshCw className="w-4 h-4 animate-spin" /> 실행 중...</>
              ) : (
                <><Play className="w-4 h-4" /> {status === 'complete' ? '재실행' : '백테스트 시작'}</>
              )}
            </button>
          </div>
        </div>
      </div>

      {/* ── 실행 중 안내 ──────────────────────────────────────────────────────── */}
      {status === 'running' && (
        <div className="p-4 bg-blue-50 border border-blue-200 rounded-xl flex items-center gap-3 text-blue-700">
          <RefreshCw className="w-5 h-5 animate-spin flex-shrink-0" />
          <div>
            <div className="font-medium">백테스팅 실행 중...</div>
            <div className="text-sm text-blue-600">
              97주 × ML 예측 + 예산 최적화 계산 중입니다. 약 30~60초 소요됩니다.
            </div>
          </div>
        </div>
      )}

      {/* ── 미실행 안내 ──────────────────────────────────────────────────────── */}
      {status === 'idle' && (
        <div className="p-8 bg-white border-2 border-dashed border-gray-200 rounded-xl text-center space-y-4">
          <BarChart2 className="w-12 h-12 text-gray-400 mx-auto" />
          <div>
            <h3 className="font-semibold text-gray-700 mb-1">백테스팅을 시작하세요</h3>
            <p className="text-gray-500 text-sm max-w-md mx-auto">
              ML 예측 + 예산 최적화를 97주 전체에 적용하여,
              실제 집행 대비 얼마나 개선되었을지 시뮬레이션합니다.
            </p>
          </div>
          <button
            onClick={startBacktest}
            className="px-6 py-3 bg-violet-600 text-white rounded-lg font-medium hover:bg-violet-700 transition-colors"
          >
            <Play className="w-4 h-4 inline mr-2" />
            97주 백테스트 시작
          </button>
        </div>
      )}

      {/* ── 결과 ─────────────────────────────────────────────────────────────── */}
      {status === 'complete' && summary && results && (
        <>
          {/* 요약 통계 카드 */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
            <SummaryCard
              label="평균 수익 개선율"
              value={fmtPct(summary.avgRevenueDeltaPct)}
              sub={`중앙값 ${fmtPct(summary.medianRevenueDeltaPct)}`}
              color={summary.avgRevenueDeltaPct >= 0 ? 'green' : 'red'}
              icon={summary.avgRevenueDeltaPct >= 0 ? TrendingUp : TrendingDown}
            />
            <SummaryCard
              label="개선 성공 주차"
              value={`${summary.weeksImproved}주`}
              sub={`전체의 ${summary.weeksImprovedPct}%`}
              color="blue"
              icon={CheckCircle}
            />
            <SummaryCard
              label="누적 추가 기대 수익"
              value={fmtDollar(summary.totalRevenueDelta)}
              sub={`${summary.totalWeeks}주 합산`}
              color={summary.totalRevenueDelta >= 0 ? 'indigo' : 'red'}
              icon={Activity}
            />
            <SummaryCard
              label="평균 ROAS 개선"
              value={fmtPct(summary.roasDeltaPct)}
              sub={`${summary.avgActualROAS.toFixed(2)}x → ${summary.avgOptimizedROAS.toFixed(2)}x`}
              color={summary.roasDeltaPct >= 0 ? 'violet' : 'red'}
              icon={TrendingUp}
            />
          </div>

          {/* 최고/최악 주차 */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="p-4 bg-green-50 border border-green-200 rounded-xl">
              <div className="text-sm text-green-600 font-medium mb-1">🏆 최대 개선 주차</div>
              <div className="flex items-center justify-between">
                <span className="font-bold text-green-800 text-lg">{summary.bestWeek}</span>
                <span className="text-green-700 font-bold text-xl">{fmtPct(summary.bestWeekImprovement)}</span>
              </div>
            </div>
            <div className="p-4 bg-red-50 border border-red-200 rounded-xl">
              <div className="text-sm text-red-600 font-medium mb-1">📉 최소 개선 주차</div>
              <div className="flex items-center justify-between">
                <span className="font-bold text-red-800 text-lg">{summary.worstWeek}</span>
                <span className="text-red-700 font-bold text-xl">{fmtPct(summary.worstWeekImprovement)}</span>
              </div>
            </div>
          </div>

          {/* 차트 */}
          <div className="bg-white rounded-xl border border-gray-200 p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-semibold text-gray-800">주차별 시계열 분석</h3>
              <div className="flex gap-2">
                {(['delta', 'revenue', 'roi'] as const).map((v) => (
                  <button
                    key={v}
                    onClick={() => setChartView(v)}
                    className={`px-3 py-1 rounded-lg text-sm font-medium transition-colors ${
                      chartView === v
                        ? 'bg-violet-600 text-white'
                        : 'bg-gray-100 text-gray-600 hover:bg-gray-200'
                    }`}
                  >
                    {v === 'delta' ? '개선율 (%)' : v === 'revenue' ? '수익 비교' : 'ROI 비교'}
                  </button>
                ))}
              </div>
            </div>
            <ResponsiveContainer width="100%" height={300}>
              {chartView === 'delta' ? (
                <BarChart data={chartData} barCategoryGap="20%">
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="week" tick={{ fontSize: 9 }} interval={Math.floor(chartData.length / 15)} />
                  <YAxis tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10 }} />
                  <Tooltip
                    formatter={(v: number) => [`${v.toFixed(1)}%`, '수익 개선율']}
                    labelFormatter={(l) => `주차: ${l}`}
                  />
                  <ReferenceLine y={0} stroke="#6b7280" strokeDasharray="4 4" />
                  <Bar
                    dataKey="delta"
                    name="수익 개선율"
                    fill="#7c3aed"
                    radius={[2, 2, 0, 0]}
                    // Color positive bars green, negative red
                  />
                </BarChart>
              ) : chartView === 'revenue' ? (
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="week" tick={{ fontSize: 9 }} interval={Math.floor(chartData.length / 15)} />
                  <YAxis tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} tick={{ fontSize: 10 }} />
                  <Tooltip
                    formatter={(v: number, name: string) => [
                      `$${v.toLocaleString()}`,
                      name === 'actualRevenue' ? '실제 수익' : '최적화 기대 수익',
                    ]}
                    labelFormatter={(l) => `주차: ${l}`}
                  />
                  <Legend formatter={(v) => (v === 'actualRevenue' ? '실제 수익' : '최적화 기대 수익')} />
                  <Line type="monotone" dataKey="actualRevenue" stroke="#6b7280" strokeWidth={1.5} dot={false} />
                  <Line type="monotone" dataKey="expectedRevenue" stroke="#7c3aed" strokeWidth={2} dot={false} />
                </LineChart>
              ) : (
                <LineChart data={chartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f0f0f0" />
                  <XAxis dataKey="week" tick={{ fontSize: 9 }} interval={Math.floor(chartData.length / 15)} />
                  <YAxis tickFormatter={(v) => `${v}%`} tick={{ fontSize: 10 }} />
                  <Tooltip
                    formatter={(v: number, name: string) => [
                      `${v.toFixed(1)}%`,
                      name === 'actualROI' ? '실제 ROI' : '최적화 기대 ROI',
                    ]}
                    labelFormatter={(l) => `주차: ${l}`}
                  />
                  <Legend formatter={(v) => (v === 'actualROI' ? '실제 ROI' : '최적화 기대 ROI')} />
                  <ReferenceLine y={0} stroke="#6b7280" strokeDasharray="4 4" />
                  <Line type="monotone" dataKey="actualROI" stroke="#6b7280" strokeWidth={1.5} dot={false} />
                  <Line type="monotone" dataKey="expectedROI" stroke="#7c3aed" strokeWidth={2} dot={false} />
                </LineChart>
              )}
            </ResponsiveContainer>
          </div>

          {/* 주차별 상세 테이블 */}
          <div className="bg-white rounded-xl border border-gray-200 overflow-hidden">
            <div className="p-4 border-b border-gray-100 flex items-center justify-between">
              <h3 className="font-semibold text-gray-800">주차별 상세 결과</h3>
              <div className="flex items-center gap-3">
                <span className="text-sm text-gray-500">정렬:</span>
                <select
                  value={sortBy}
                  onChange={(e) => { setSortBy(e.target.value as 'week' | 'improvement'); setPage(0); }}
                  className="text-sm border border-gray-200 rounded-lg px-2 py-1"
                >
                  <option value="week">주차순</option>
                  <option value="improvement">개선율순</option>
                </select>
                <span className="text-sm text-gray-400">{tableData.length}주 전체</span>
              </div>
            </div>
            <div className="overflow-x-auto">
              <table className="w-full text-sm">
                <thead className="bg-gray-50">
                  <tr>
                    <th className="px-4 py-3 text-left text-gray-600 font-medium">주차</th>
                    <th className="px-4 py-3 text-right text-gray-600 font-medium">캠페인 수</th>
                    <th className="px-4 py-3 text-right text-gray-600 font-medium">실제 수익</th>
                    <th className="px-4 py-3 text-right text-gray-600 font-medium">최적화 기대 수익</th>
                    <th className="px-4 py-3 text-right text-gray-600 font-medium">실제 ROI</th>
                    <th className="px-4 py-3 text-right text-gray-600 font-medium">최적화 ROI</th>
                    <th className="px-4 py-3 text-right text-gray-600 font-medium">수익 개선율</th>
                    <th className="px-4 py-3 text-center text-gray-600 font-medium">판정</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-100">
                  {pagedData.map((row) => (
                    <tr key={row.week} className="hover:bg-gray-50">
                      <td className="px-4 py-3 font-medium text-gray-800">{row.week}</td>
                      <td className="px-4 py-3 text-right text-gray-600">{row.campaignCount}</td>
                      <td className="px-4 py-3 text-right text-gray-700">${fmt(row.actualRevenue)}</td>
                      <td className="px-4 py-3 text-right font-medium text-violet-700">${fmt(row.expectedRevenue)}</td>
                      <td className="px-4 py-3 text-right text-gray-600">{(row.actualROI * 100).toFixed(1)}%</td>
                      <td className="px-4 py-3 text-right text-violet-600">{(row.expectedROI * 100).toFixed(1)}%</td>
                      <td className={`px-4 py-3 text-right font-bold ${row.revenueDeltaPct >= 0 ? 'text-green-600' : 'text-red-500'}`}>
                        {fmtPct(row.revenueDeltaPct)}
                      </td>
                      <td className="px-4 py-3 text-center">
                        {row.improved ? (
                          <span className="px-2 py-0.5 bg-green-100 text-green-700 rounded-full text-xs">개선</span>
                        ) : (
                          <span className="px-2 py-0.5 bg-red-100 text-red-600 rounded-full text-xs">미개선</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {/* 페이지네이션 */}
            {totalPages > 1 && (
              <div className="p-4 border-t border-gray-100 flex items-center justify-between">
                <span className="text-sm text-gray-500">
                  {page * PAGE_SIZE + 1}–{Math.min((page + 1) * PAGE_SIZE, tableData.length)} / {tableData.length}주
                </span>
                <div className="flex gap-2">
                  <button
                    onClick={() => setPage((p) => Math.max(0, p - 1))}
                    disabled={page === 0}
                    className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 disabled:opacity-40 rounded-lg"
                  >
                    이전
                  </button>
                  <span className="px-3 py-1 text-sm text-gray-600">
                    {page + 1} / {totalPages}
                  </span>
                  <button
                    onClick={() => setPage((p) => Math.min(totalPages - 1, p + 1))}
                    disabled={page === totalPages - 1}
                    className="px-3 py-1 text-sm bg-gray-100 hover:bg-gray-200 disabled:opacity-40 rounded-lg"
                  >
                    다음
                  </button>
                </div>
              </div>
            )}
          </div>

          {/* 방법론 설명 */}
          <div className="p-4 bg-gray-50 border border-gray-200 rounded-xl">
            <div className="flex items-start gap-2 text-gray-600">
              <AlertCircle className="w-4 h-4 mt-0.5 flex-shrink-0 text-gray-400" />
              <div className="text-sm space-y-1">
                <div className="font-medium text-gray-700">방법론 안내</div>
                <div>
                  각 주차의 <strong>실제 캠페인 데이터</strong>에 ML ROI 예측 + 예산 최적화를 적용합니다.
                  동일한 총 예산 내에서 고수익 캠페인 위주로 재배분할 경우의 기대 수익을 계산하여
                  실제 집행 결과와 비교합니다.
                </div>
                <div className="text-gray-500">
                  * 기대 수익 = Σ(추천 예산 × 캠페인별 예측 ROAS) · 미래 데이터 미사용 (Walk-forward 방식)
                </div>
              </div>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

// ─── 요약 카드 서브컴포넌트 ────────────────────────────────────────────────────

interface SummaryCardProps {
  label: string;
  value: string;
  sub?: string;
  color: 'green' | 'red' | 'blue' | 'indigo' | 'violet';
  icon: React.ElementType;
}

const colorMap = {
  green:  { bg: 'bg-green-50',  border: 'border-green-200',  text: 'text-green-800',  icon: 'text-green-500' },
  red:    { bg: 'bg-red-50',    border: 'border-red-200',    text: 'text-red-800',    icon: 'text-red-500' },
  blue:   { bg: 'bg-blue-50',   border: 'border-blue-200',   text: 'text-blue-800',   icon: 'text-blue-500' },
  indigo: { bg: 'bg-indigo-50', border: 'border-indigo-200', text: 'text-indigo-800', icon: 'text-indigo-500' },
  violet: { bg: 'bg-violet-50', border: 'border-violet-200', text: 'text-violet-800', icon: 'text-violet-500' },
};

function SummaryCard({ label, value, sub, color, icon: Icon }: SummaryCardProps) {
  const c = colorMap[color];
  return (
    <div className={`p-4 ${c.bg} border ${c.border} rounded-xl`}>
      <div className="flex items-center gap-2 mb-2">
        <Icon className={`w-4 h-4 ${c.icon}`} />
        <span className="text-xs text-gray-500 font-medium">{label}</span>
      </div>
      <div className={`text-2xl font-bold ${c.text}`}>{value}</div>
      {sub && <div className="text-xs text-gray-400 mt-1">{sub}</div>}
    </div>
  );
}
