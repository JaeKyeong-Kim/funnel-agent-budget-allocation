import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Activity, BarChart2, Brain, Bot, Calendar, CheckCircle, History, Settings, TrendingUp } from 'lucide-react';
import { DataTable } from './components/DataTable';
import { MLPredictions } from './components/MLPredictions';
import { LLMExplanation } from './components/LLMExplanation';
import { ConstraintsPanel } from './components/ConstraintsPanel';
import { OptimizationResults } from './components/OptimizationResults';
import { BudgetRecommendation } from './components/BudgetRecommendation';
import { MichelangeloFlow } from './components/MichelangeloFlow';
import { HistoryLog } from './components/HistoryLog';
import { ApprovalPanel } from './components/ApprovalPanel';
import { WeekSelector } from './components/WeekSelector';
import { WeekComparison } from './components/WeekComparison';
import { AgentChat } from './components/AgentChat';
import { AgentControlCenter } from './components/AgentControlCenter';
import { BacktestReport } from './components/BacktestReport';
import {
  CampaignData,
  ConstraintSettings,
  FlowStatus,
  ForecastedWeekData,
  HistoryEntry,
  HolidayContext,
  LLMOutput,
  ScenarioInsight,
  ScenarioReview,
  WeekSummary,
} from './types';

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  `${window.location.protocol}//${window.location.hostname}:8000/api`;

const tabs = [
  { id: 'overview', label: 'Data Overview', icon: Activity },
  { id: 'explanation', label: 'AI Insights & Recommendations', icon: Brain },
  { id: 'constraints', label: 'Budget Allocation', icon: Settings },
  { id: 'comparison', label: 'W+1 예산 계획', icon: Calendar },
  { id: 'approval', label: 'Review & Approve', icon: CheckCircle },
  { id: 'agent', label: 'EDMOND Agent', icon: Bot },
  { id: 'backtest', label: '97주 백테스팅', icon: BarChart2 },
];

export default function App() {
  const [activeTab, setActiveTab] = useState('overview');
  const [weekPeriod, setWeekPeriod] = useState(1);
  const [weeks, setWeeks] = useState<WeekSummary[]>([]);
  const [currentWeek, setCurrentWeek] = useState<string | null>(null);
  const [weeklyDataStore, setWeeklyDataStore] = useState<Record<string, CampaignData[]>>({});
  const [weeklyConstraintsStore, setWeeklyConstraintsStore] = useState<Record<string, ConstraintSettings>>({});
  const [weeklyHistoryStore, setWeeklyHistoryStore] = useState<Record<string, HistoryEntry[]>>({});
  const [weeklyFlowStore, setWeeklyFlowStore] = useState<Record<string, FlowStatus>>({});
  const [weeklyLLMStore, setWeeklyLLMStore] = useState<Record<string, LLMOutput>>({});
  const [weeklyScenarioInsightsStore, setWeeklyScenarioInsightsStore] = useState<Record<string, ScenarioInsight[]>>({});
  const [weeklyScenarioReviewStore, setWeeklyScenarioReviewStore] = useState<Record<string, ScenarioReview>>({});
  const [weeklyTrendsStore, setWeeklyTrendsStore] = useState<Record<string, any[]>>({});
  const [weeklyForecastStore, setWeeklyForecastStore] = useState<Record<string, ForecastedWeekData>>({});
  const [weeklyHolidayStore, setWeeklyHolidayStore] = useState<Record<string, HolidayContext | null>>({});
  const [weeklyTrendSignalStore, setWeeklyTrendSignalStore] = useState<Record<string, any | null>>({});
  const [optimizationCounts, setOptimizationCounts] = useState<Record<string, number>>({});
  const [showHistory, setShowHistory] = useState(true);
  const [isOptimizing, setIsOptimizing] = useState(false);
  const [loadingWeek, setLoadingWeek] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [scenarioLoading, setScenarioLoading] = useState(false);

  const fetchingWeeks = useRef<Set<string>>(new Set());

  const availableWeeks = useMemo(() => weeks.map((week) => week.week), [weeks]);

  // Retry fetch with exponential backoff
  const fetchWithRetry = async (url: string, maxRetries = 5, initialDelay = 1000): Promise<Response> => {
    for (let attempt = 0; attempt <= maxRetries; attempt++) {
      try {
        const res = await fetch(url);
        if (res.ok) return res;
        
        // If it's a 5xx error or network error, retry
        if (attempt < maxRetries && (res.status >= 500 || res.status === 0)) {
          const delay = initialDelay * Math.pow(2, attempt);
          console.log(`Attempt ${attempt + 1} failed, retrying in ${delay}ms...`);
          await new Promise(resolve => setTimeout(resolve, delay));
          continue;
        }
        
        return res;
      } catch (err) {
        // Network error, retry
        if (attempt < maxRetries) {
          const delay = initialDelay * Math.pow(2, attempt);
          console.log(`Network error on attempt ${attempt + 1}, retrying in ${delay}ms...`, err);
          await new Promise(resolve => setTimeout(resolve, delay));
          continue;
        }
        throw err;
      }
    }
    throw new Error('Max retries exceeded');
  };

  const fetchWeekSnapshot = useCallback(
    async (week: string) => {
      // Create cache key that includes period
      const cacheKey = `${week}-p${weekPeriod}`;
      if (fetchingWeeks.current.has(cacheKey)) return;
      fetchingWeeks.current.add(cacheKey);

      try {
        setLoadingWeek(true);
        const res = await fetchWithRetry(`${API_BASE}/weeks/${week}?period=${weekPeriod}`);
        if (!res.ok) {
          throw new Error(await res.text());
        }
        const snapshot = await res.json();
        // Store data with cache key that includes period
        setWeeklyDataStore((prev) => ({ ...prev, [cacheKey]: snapshot.campaigns }));
        setWeeklyConstraintsStore((prev) => ({ ...prev, [cacheKey]: snapshot.constraints }));
        setWeeklyHistoryStore((prev) => ({ ...prev, [cacheKey]: snapshot.history }));
        setWeeklyFlowStore((prev) => ({ ...prev, [cacheKey]: snapshot.flowStatus }));
        setWeeklyLLMStore((prev) => ({ ...prev, [cacheKey]: snapshot.llmAnalysis }));
        setOptimizationCounts((prev) => ({ ...prev, [cacheKey]: snapshot.optimizationCount }));
        setWeeklyScenarioInsightsStore((prev) => ({ ...prev, [cacheKey]: snapshot.scenarioInsights }));
        setWeeklyScenarioReviewStore((prev) => ({ ...prev, [cacheKey]: snapshot.scenarioReview }));
        setWeeklyTrendsStore((prev) => ({ ...prev, [cacheKey]: snapshot.weekTrends || [] }));
        setWeeklyHolidayStore((prev) => ({ ...prev, [cacheKey]: snapshot.holidayContext ?? null }));
        setWeeklyTrendSignalStore((prev) => ({ ...prev, [cacheKey]: snapshot.trendSignal ?? null }));
        // [W+1 예측] forecastedNextWeek 저장 — WeekComparison 탭에서 사용
        if (snapshot.forecastedNextWeek) {
          setWeeklyForecastStore((prev) => ({ ...prev, [cacheKey]: snapshot.forecastedNextWeek as ForecastedWeekData }));
        }
      } catch (err) {
        console.error(err);
        setError('Failed to load weekly data after multiple attempts. Please check if backend is running.');
      } finally {
        fetchingWeeks.current.delete(cacheKey);
        setLoadingWeek(false);
      }
    },
    [weekPeriod],
  );

  useEffect(() => {
    async function bootstrap() {
      try {
        const res = await fetchWithRetry(`${API_BASE}/weeks`);
        if (!res.ok) {
          throw new Error(await res.text());
        }
        const payload = await res.json();
        setWeeks(payload.weeks);
        const defaultWeek = payload.defaultWeek || payload.weeks.at(-1)?.week;
        if (defaultWeek) {
          setCurrentWeek(defaultWeek);
          fetchWeekSnapshot(defaultWeek);
        }
        payload.weeks.slice(-4).forEach((week: WeekSummary) => fetchWeekSnapshot(week.week));
      } catch (err) {
        console.error(err);
        setError('Failed to load week list after multiple attempts. Please ensure backend is running and restart the application.');
      }
    }
    bootstrap();
  }, [fetchWeekSnapshot]);

  useEffect(() => {
    const cacheKey = currentWeek ? `${currentWeek}-p${weekPeriod}` : '';
    if (currentWeek && !weeklyDataStore[cacheKey]) {
      fetchWeekSnapshot(currentWeek);
      
      // Also fetch previous week for comparison in Scenario Analysis tab
      const currentIndex = availableWeeks.indexOf(currentWeek);
      if (currentIndex > 0) {
        const previousWeek = availableWeeks[currentIndex - 1];
        const previousCacheKey = `${previousWeek}-p${weekPeriod}`;
        if (!weeklyDataStore[previousCacheKey]) {
          fetchWeekSnapshot(previousWeek);
        }
      }
    }
  }, [currentWeek, weekPeriod, weeklyDataStore, fetchWeekSnapshot, availableWeeks]);

  // Refetch data when weekPeriod changes
  useEffect(() => {
    if (currentWeek) {
      fetchWeekSnapshot(currentWeek);
    }
  }, [weekPeriod, currentWeek, fetchWeekSnapshot]);

  // Use cache key that includes period for data retrieval
  const cacheKey = currentWeek ? `${currentWeek}-p${weekPeriod}` : '';
  const weeklyData = cacheKey ? weeklyDataStore[cacheKey] ?? [] : [];
  const constraints = cacheKey ? weeklyConstraintsStore[cacheKey] : undefined;
  const historyLog = cacheKey ? weeklyHistoryStore[cacheKey] ?? [] : [];
  const flowStatus = cacheKey ? weeklyFlowStore[cacheKey] ?? getDefaultFlowStatus(currentWeek || undefined) : getDefaultFlowStatus();
  const llmAnalysis = cacheKey ? weeklyLLMStore[cacheKey] : undefined;
  const optimizationCount = cacheKey ? optimizationCounts[cacheKey] ?? 0 : 0;
  const scenarioInsights = cacheKey ? weeklyScenarioInsightsStore[cacheKey] ?? [] : [];
  const scenarioReview = cacheKey ? weeklyScenarioReviewStore[cacheKey] : undefined;
  const holidayContext = cacheKey ? weeklyHolidayStore[cacheKey] ?? null : null;
  const trendSignal = cacheKey ? weeklyTrendSignalStore[cacheKey] ?? null : null;

  const handleWeekChange = (week: string) => {
    setCurrentWeek(week);
    fetchWeekSnapshot(week);
  };

  const handleOptimize = async (updatedConstraints: ConstraintSettings) => {
    if (!currentWeek) return;
    setIsOptimizing(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/weeks/${currentWeek}/optimize?period=${weekPeriod}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ constraints: updatedConstraints }),
      });
      if (!res.ok) throw new Error(await res.text());
      const result = await res.json();
      
      // Use cache key that includes period
      const cacheKey = `${currentWeek}-p${weekPeriod}`;
      
      setWeeklyDataStore((prev) => ({ ...prev, [cacheKey]: result.optimizedCampaigns }));
      setWeeklyConstraintsStore((prev) => ({ ...prev, [cacheKey]: updatedConstraints }));
      setWeeklyFlowStore((prev) => ({ ...prev, [cacheKey]: result.flowStatus }));
      setOptimizationCounts((prev) => ({ ...prev, [cacheKey]: result.optimizationCount }));
      setWeeklyHistoryStore((prev) => ({
        ...prev,
        [cacheKey]: [result.historyEntry, ...(prev[cacheKey] || [])],
      }));
      setWeeklyLLMStore((prev) => ({
        ...prev,
        [cacheKey]: result.llmAnalysis ?? prev[cacheKey],
      }));
    } catch (err) {
      console.error(err);
      setError('Optimization execution failed.');
    } finally {
      setIsOptimizing(false);
    }
  };

  const handleScenarioSubmit = async (text: string, category: ScenarioInsight['category']) => {
    if (!currentWeek) return;
    setScenarioLoading(true);
    setError(null);
    try {
      const res = await fetch(`${API_BASE}/weeks/${currentWeek}/scenario`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text, category }),
      });
      if (!res.ok) throw new Error(await res.text());
      const payload = await res.json();
      const cacheKeyForWeek = `${currentWeek}-p${weekPeriod}`;
      setWeeklyScenarioInsightsStore((prev) => ({ ...prev, [cacheKeyForWeek]: payload.scenarioInsights }));
      setWeeklyScenarioReviewStore((prev) => ({ ...prev, [cacheKeyForWeek]: payload.scenarioReview }));
      setWeeklyLLMStore((prev) => ({ ...prev, [cacheKeyForWeek]: payload.llmAnalysis }));
    } catch (err) {
      console.error(err);
      setError('Failed to share scenario insights.');
    } finally {
      setScenarioLoading(false);
    }
  };

  const handleApproval = async (approved: boolean, notes: string) => {
    if (!currentWeek) return;
    try {
      const res = await fetch(`${API_BASE}/weeks/${currentWeek}/approve?period=${weekPeriod}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ approved, notes }),
      });
      if (!res.ok) throw new Error(await res.text());
      const payload = await res.json();
      
      // Use cache key that includes period
      const cacheKey = `${currentWeek}-p${weekPeriod}`;
      
      setWeeklyFlowStore((prev) => ({ ...prev, [cacheKey]: payload.flowStatus }));
      setWeeklyHistoryStore((prev) => ({
        ...prev,
        [cacheKey]: [payload.historyEntry, ...(prev[cacheKey] || [])],
      }));
    } catch (err) {
      console.error(err);
      setError('Error occurred during approval process.');
    }
  };

  const renderContent = () => {
    if (!currentWeek) {
      return (
        <div className="bg-white p-8 rounded-lg shadow-sm border border-gray-200 text-center">
          <p className="text-gray-600">Loading weekly data...</p>
        </div>
      );
    }

    if (!weeklyData.length && loadingWeek) {
      return (
        <div className="bg-white p-8 rounded-lg shadow-sm border border-gray-200 text-center">
          <p className="text-gray-600">Loading data...</p>
        </div>
      );
    }

    switch (activeTab) {
      case 'overview':
        return (
          <div className="space-y-6">
            <AgentControlCenter
              currentWeek={currentWeek}
              constraints={constraints}
              onApplyRecommendations={handleOptimize}
            />
            <DataTable data={weeklyData} />
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              <MLPredictions data={weeklyData} holidayContext={holidayContext} trendSignal={trendSignal} />
              <LLMExplanation analysis={llmAnalysis} fallbackData={weeklyData} scenarioInsights={scenarioInsights} />
            </div>
          </div>
        );
      case 'predictions':
        return (
          <div className="space-y-6">
            <MLPredictions data={weeklyData} detailed holidayContext={holidayContext} trendSignal={trendSignal} />
            <OptimizationResults data={weeklyData} constraints={constraints} scenarioReview={scenarioReview} />
          </div>
        );
      case 'explanation':
        return (
          <div className="space-y-6">
            <BudgetRecommendation data={weeklyData} />
            <LLMExplanation analysis={llmAnalysis} fallbackData={weeklyData} detailed scenarioInsights={scenarioInsights} />
          </div>
        );
      case 'constraints':
        return (
          constraints && (
            <div className="space-y-6">
              <ConstraintsPanel
                constraints={constraints}
                onOptimize={handleOptimize}
                data={weeklyData}
                loading={isOptimizing}
                scenarioInsights={scenarioInsights}
                onScenarioSubmit={handleScenarioSubmit}
                scenarioLoading={scenarioLoading}
              />
              <OptimizationResults data={weeklyData} constraints={constraints} scenarioReview={scenarioReview} />
            </div>
          )
        );
      case 'comparison':
        const cacheKey = `${currentWeek}-p${weekPeriod}`;
        const weekTrends = weeklyTrendsStore[cacheKey] || [];
        return (
          <WeekComparison
            weeklyDataStore={weeklyDataStore}
            currentWeek={currentWeek}
            weekPeriod={weekPeriod}
            scenarioReview={scenarioReview}
            llmForwardLook={llmAnalysis?.forwardLook}
            scenarioInsights={scenarioInsights}
            referencedTrends={weekTrends}
            forecastedNextWeek={weeklyForecastStore[cacheKey]}
          />
        );
      case 'approval':
        const approvalCacheKey = `${currentWeek}-p${weekPeriod}`;
        const approvalTrends = weeklyTrendsStore[approvalCacheKey] || [];
        return (
          constraints && (
            <ApprovalPanel
              data={weeklyData}
              constraints={constraints}
              onApprove={handleApproval}
              flowStatus={flowStatus}
              currentWeek={currentWeek}
              weekTrends={approvalTrends}
            />
          )
        );
      case 'agent':
        return (
          <div className="space-y-4">
            {/* 공존 안내 배너 */}
            <div className="p-4 bg-gradient-to-r from-indigo-600 to-purple-700 rounded-xl text-white">
              <div className="flex items-center gap-3">
                <Bot className="w-8 h-8 opacity-90" />
                <div>
                  <h2 className="font-bold text-lg">EDMOND Agent — 자율 분석 + AI 채팅</h2>
                  <p className="text-indigo-200 text-sm">
                    왼쪽: 에이전트가 자동 분석한 인사이트 · 오른쪽: 직접 질문하는 대화형 AI
                  </p>
                </div>
                <div className="ml-auto flex flex-wrap gap-2 text-xs">
                  {['🤖 자율 분석', '💬 AI 채팅', '⚡ 예산 추천', '🔍 이상 감지'].map((tag) => (
                    <span key={tag} className="px-2 py-1 bg-white/20 rounded-full">{tag}</span>
                  ))}
                </div>
              </div>
            </div>

            {/* 2-column split: 자율 분석 | AI 채팅 */}
            <div className="grid grid-cols-1 xl:grid-cols-2 gap-6">
              {/* 왼쪽: 자율 분석 결과 (AgentControlCenter) */}
              <div className="space-y-3">
                <div className="flex items-center gap-2 px-1">
                  <span className="text-lg">🤖</span>
                  <h3 className="font-semibold text-gray-800">자율 분석 · 예산 추천</h3>
                  <span className="px-2 py-0.5 bg-indigo-100 text-indigo-700 text-xs rounded-full">Auto</span>
                  <span className="text-xs text-gray-400 ml-auto">에이전트가 자동 실행 → 추천안을 바로 적용</span>
                </div>
                <AgentControlCenter
                  currentWeek={currentWeek}
                  constraints={constraints}
                  onApplyRecommendations={handleOptimize}
                />
              </div>

              {/* 오른쪽: AI 채팅 */}
              <div className="space-y-3">
                <div className="flex items-center gap-2 px-1">
                  <span className="text-lg">💬</span>
                  <h3 className="font-semibold text-gray-800">AI에게 직접 질문</h3>
                  <span className="px-2 py-0.5 bg-purple-100 text-purple-700 text-xs rounded-full">Chat</span>
                  <span className="text-xs text-gray-400 ml-auto">ROI, 트렌드, 예산 조정 등 자유롭게 질문</span>
                </div>
                <AgentChat currentWeek={currentWeek} constraints={constraints} />
              </div>
            </div>
          </div>
        );
      case 'backtest':
        return <BacktestReport />;
      default:
        return null;
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      <div className="bg-white border-b border-gray-200">
        <div className="max-w-[1600px] mx-auto px-6 py-4 flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <div>
              <h1 className="text-gray-900 mb-1">EDMOND AI</h1>
              <p className="text-gray-600">AI-Based Marketing Expert Decision Model for Optimization and Narrative Discovery</p>
            </div>
            <WeekSelector
              currentWeek={currentWeek || ''}
              onWeekChange={handleWeekChange}
              availableWeeks={availableWeeks}
              weekPeriod={weekPeriod}
              onWeekPeriodChange={setWeekPeriod}
            />
          </div>
          {error && (
            <div className="p-3 bg-red-50 border border-red-200 rounded-lg text-red-700">{error}</div>
          )}
        </div>
      </div>

      <div className="max-w-[1600px] mx-auto px-6 py-4">
        <MichelangeloFlow status={flowStatus} currentWeek={currentWeek || undefined} optimizationCount={optimizationCount} />
      </div>

      <div className="max-w-[1600px] mx-auto px-6 py-6">
        <div className="flex gap-6">
          <div className="flex-1">
            <div className="mb-6">
              <div className="flex gap-2 border-b-2 border-gray-200 overflow-x-auto">
                {tabs.map((tab) => {
                  const Icon = tab.icon;
                  return (
                    <button
                      key={tab.id}
                      onClick={() => setActiveTab(tab.id)}
                      className={`flex items-center gap-2 px-6 py-4 border-b-4 transition-all duration-200 ${
                        activeTab === tab.id
                          ? 'border-blue-600 text-blue-600 bg-blue-50'
                          : 'border-transparent text-gray-600 hover:text-gray-900 hover:bg-gray-50'
                      }`}
                    >
                      <Icon className="w-5 h-5" />
                      <span>{tab.label}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            {renderContent()}
          </div>

          {showHistory && (
            <div className="w-96">
              <div className="sticky top-6 space-y-2">
                <div className="flex justify-end">
                  <button
                    onClick={() => setShowHistory(false)}
                    className="text-sm text-gray-500 hover:text-gray-800 underline"
                  >
                    Hide History
                  </button>
                </div>
                <HistoryLog log={historyLog} currentWeek={currentWeek || undefined} />
              </div>
            </div>
          )}

          {!showHistory && (
            <button
              onClick={() => setShowHistory(true)}
              className="fixed right-6 top-32 p-4 bg-blue-600 text-white rounded-full shadow-lg hover:bg-blue-700 transition-colors"
            >
              <History className="w-6 h-6" />
            </button>
          )}
        </div>
      </div>
    </div>
  );
}

function getDefaultFlowStatus(week?: string): FlowStatus {
  return {
    week,
    dataIngestion: 'pending',
    mlPrediction: 'pending',
    llmExplanation: 'pending',
    constraintApplication: 'pending',
    optimization: 'pending',
    humanApproval: 'pending',
  };
}
