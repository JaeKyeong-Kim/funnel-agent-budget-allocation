import { useState, useRef, useEffect } from 'react';
import {
  Bot,
  Send,
  User,
  Loader2,
  Wrench,
  TrendingUp,
  AlertTriangle,
  DollarSign,
  Lightbulb,
  RefreshCw,
  ChevronDown,
  ChevronUp,
  Zap,
} from 'lucide-react';
import { ConstraintSettings } from '../types';

interface AgentMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  timestamp: Date;
  toolsUsed?: string[];
  iterations?: number;
  budgetRecommendations?: { campaign: string; change: number; recommendedSpend: number }[];
  keyInsights?: string[];
  anomalies?: string[];
  loading?: boolean;
}

interface Props {
  currentWeek: string;
  constraints?: ConstraintSettings;
}

const TOOL_ICONS: Record<string, { icon: string; label: string; color: string }> = {
  run_ml_prediction: { icon: '🧠', label: 'ML 예측', color: 'bg-purple-100 text-purple-700' },
  run_optimization: { icon: '⚡', label: '예산 최적화', color: 'bg-blue-100 text-blue-700' },
  get_trend_data: { icon: '📈', label: '트렌드 분석', color: 'bg-green-100 text-green-700' },
  get_marketing_intelligence: { icon: '🎯', label: '마케팅 인텔리전스', color: 'bg-orange-100 text-orange-700' },
  check_constraint_feasibility: { icon: '✅', label: '제약 검증', color: 'bg-teal-100 text-teal-700' },
  identify_anomalies: { icon: '🔍', label: '이상 감지', color: 'bg-red-100 text-red-700' },
  generate_final_analysis: { icon: '📊', label: '최종 분석', color: 'bg-indigo-100 text-indigo-700' },
};

const QUICK_QUESTIONS = [
  '이번 주 ROI가 가장 높은 캠페인은?',
  '예산을 10% 줄이면 어떤 영향이 있나요?',
  '최신 시장 트렌드를 반영해서 예산을 재배분해줘',
  '성과가 낮은 캠페인을 찾아서 개선 방안을 제시해줘',
  '소셜 미디어 채널 예산을 늘리면 어떻게 될까?',
  '이상 징후가 있는 캠페인이 있나요?',
];

const API_BASE =
  import.meta.env.VITE_API_BASE_URL ||
  `${window.location.protocol}//${window.location.hostname}:8000/api`;

export function AgentChat({ currentWeek, constraints }: Props) {
  const [messages, setMessages] = useState<AgentMessage[]>([
    {
      id: 'welcome',
      role: 'assistant',
      content: `안녕하세요! 저는 **EDMOND AI 에이전트**입니다. 🤖\n\n${currentWeek} 주간 마케팅 예산 분석을 도와드리겠습니다.\n\n다음과 같은 것들을 도와드릴 수 있어요:\n- 📊 **예산 최적화** — ROI를 최대화하는 배분 계산\n- 📈 **트렌드 분석** — 최신 시장 트렌드 반영\n- 🧠 **ML 예측** — 캠페인별 ROI/ROAS 예측\n- 🔍 **이상 감지** — 성과 이상 징후 탐지\n- 💡 **인사이트** — 데이터 기반 의사결정 지원\n\n무엇이든 물어보세요!`,
      timestamp: new Date(),
    },
  ]);
  const [inputValue, setInputValue] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [showQuickQ, setShowQuickQ] = useState(true);
  const [expandedMsg, setExpandedMsg] = useState<string | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  const sendMessage = async (text: string) => {
    if (!text.trim() || isLoading) return;

    const userMsg: AgentMessage = {
      id: Date.now().toString(),
      role: 'user',
      content: text.trim(),
      timestamp: new Date(),
    };

    const loadingMsg: AgentMessage = {
      id: `loading-${Date.now()}`,
      role: 'assistant',
      content: '',
      timestamp: new Date(),
      loading: true,
    };

    setMessages((prev) => [...prev, userMsg, loadingMsg]);
    setInputValue('');
    setIsLoading(true);
    setShowQuickQ(false);

    // 이전 대화 히스토리 (로딩 메시지 제외)
    const history = messages
      .filter((m) => !m.loading && m.id !== 'welcome')
      .map((m) => ({ role: m.role, content: m.content }));

    try {
      const res = await fetch(`${API_BASE}/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          week: currentWeek,
          message: text.trim(),
          constraints: constraints || null,
          history,
        }),
      });

      if (!res.ok) {
        const errText = await res.text();
        throw new Error(errText);
      }

      const data = await res.json();

      const assistantMsg: AgentMessage = {
        id: Date.now().toString(),
        role: 'assistant',
        content: data.reply,
        timestamp: new Date(),
        toolsUsed: data.toolsUsed || [],
        iterations: data.iterations || 0,
        budgetRecommendations: data.budgetRecommendations || [],
        keyInsights: data.keyInsights || [],
        anomalies: data.anomalies || [],
      };

      setMessages((prev) => prev.filter((m) => !m.loading).concat(assistantMsg));
    } catch (err) {
      const errMsg: AgentMessage = {
        id: Date.now().toString(),
        role: 'assistant',
        content: `❌ 오류가 발생했습니다: ${err instanceof Error ? err.message : '알 수 없는 오류'}\n\n백엔드 서버가 실행 중인지 확인해주세요.`,
        timestamp: new Date(),
      };
      setMessages((prev) => prev.filter((m) => !m.loading).concat(errMsg));
    } finally {
      setIsLoading(false);
    }
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      sendMessage(inputValue);
    }
  };

  const formatContent = (content: string) => {
    // 간단한 마크다운 처리
    return content
      .split('\n')
      .map((line, i) => {
        const boldLine = line.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
        if (line.startsWith('- ')) {
          return (
            <li key={i} className="ml-4 list-disc" dangerouslySetInnerHTML={{ __html: boldLine.slice(2) }} />
          );
        }
        if (line.startsWith('# ')) {
          return <h3 key={i} className="font-bold text-base mt-2" dangerouslySetInnerHTML={{ __html: boldLine.slice(2) }} />;
        }
        if (line === '') return <br key={i} />;
        return <p key={i} className="leading-relaxed" dangerouslySetInnerHTML={{ __html: boldLine }} />;
      });
  };

  return (
    <div className="flex flex-col h-[calc(100vh-260px)] min-h-[500px] bg-white rounded-lg shadow-sm border border-gray-200 overflow-hidden">
      {/* 헤더 */}
      <div className="px-6 py-4 border-b border-gray-200 bg-gradient-to-r from-indigo-50 to-purple-50 flex-shrink-0">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="relative">
              <div className="w-10 h-10 rounded-full bg-indigo-600 flex items-center justify-center">
                <Bot className="w-6 h-6 text-white" />
              </div>
              <div className="absolute -bottom-0.5 -right-0.5 w-3 h-3 bg-green-500 rounded-full border-2 border-white" />
            </div>
            <div>
              <h2 className="font-bold text-gray-900 flex items-center gap-2">
                EDMOND Agent
                <span className="text-xs px-2 py-0.5 bg-indigo-100 text-indigo-700 rounded-full font-normal">
                  ReAct · GPT-4o-mini
                </span>
              </h2>
              <p className="text-xs text-gray-500">
                {currentWeek} · 7개 전문 도구 · 자율 판단 실행
              </p>
            </div>
          </div>
          <div className="flex items-center gap-2 text-xs text-gray-500">
            <Zap className="w-3 h-3 text-yellow-500" />
            <span>실시간 에이전트</span>
          </div>
        </div>
      </div>

      {/* 메시지 목록 */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {messages.map((msg) => (
          <div key={msg.id} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : 'flex-row'}`}>
            {/* 아바타 */}
            <div className="flex-shrink-0">
              {msg.role === 'assistant' ? (
                <div className="w-8 h-8 rounded-full bg-indigo-600 flex items-center justify-center">
                  <Bot className="w-4 h-4 text-white" />
                </div>
              ) : (
                <div className="w-8 h-8 rounded-full bg-gray-700 flex items-center justify-center">
                  <User className="w-4 h-4 text-white" />
                </div>
              )}
            </div>

            {/* 메시지 바디 */}
            <div className={`flex flex-col gap-2 max-w-[78%] ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
              {/* 로딩 버블 */}
              {msg.loading ? (
                <div className="px-4 py-3 rounded-2xl bg-gray-100 text-gray-700 rounded-tl-sm">
                  <div className="flex items-center gap-2">
                    <Loader2 className="w-4 h-4 animate-spin text-indigo-600" />
                    <span className="text-sm text-gray-500">EDMOND 에이전트가 분석 중...</span>
                  </div>
                  <div className="flex gap-1 mt-2">
                    {['ML 예측', '최적화', '트렌드'].map((step, i) => (
                      <span
                        key={step}
                        className="text-xs px-2 py-0.5 bg-indigo-100 text-indigo-600 rounded-full animate-pulse"
                        style={{ animationDelay: `${i * 0.3}s` }}
                      >
                        {step}
                      </span>
                    ))}
                  </div>
                </div>
              ) : (
                <>
                  {/* 메인 텍스트 버블 */}
                  <div
                    className={`px-4 py-3 rounded-2xl text-sm leading-relaxed ${
                      msg.role === 'user'
                        ? 'bg-indigo-600 text-white rounded-tr-sm'
                        : 'bg-gray-100 text-gray-800 rounded-tl-sm'
                    }`}
                  >
                    {msg.role === 'assistant' ? (
                      <div className="space-y-1">{formatContent(msg.content)}</div>
                    ) : (
                      msg.content
                    )}
                  </div>

                  {/* 에이전트 메타 정보 (툴 사용 내역 등) */}
                  {msg.role === 'assistant' && (msg.toolsUsed?.length || 0) > 0 && (
                    <div className="w-full">
                      <button
                        onClick={() => setExpandedMsg(expandedMsg === msg.id ? null : msg.id)}
                        className="flex items-center gap-1 text-xs text-gray-400 hover:text-gray-600 transition-colors"
                      >
                        <Wrench className="w-3 h-3" />
                        <span>
                          {msg.toolsUsed?.length}개 도구 실행 · {msg.iterations}회 추론
                        </span>
                        {expandedMsg === msg.id ? (
                          <ChevronUp className="w-3 h-3" />
                        ) : (
                          <ChevronDown className="w-3 h-3" />
                        )}
                      </button>

                      {expandedMsg === msg.id && (
                        <div className="mt-2 p-3 bg-gray-50 rounded-lg border border-gray-200 space-y-3">
                          {/* 도구 목록 */}
                          {(msg.toolsUsed?.length || 0) > 0 && (
                            <div>
                              <p className="text-xs font-medium text-gray-500 mb-1.5">🔧 실행된 도구</p>
                              <div className="flex flex-wrap gap-1.5">
                                {msg.toolsUsed?.map((tool) => {
                                  const info = TOOL_ICONS[tool];
                                  return info ? (
                                    <span
                                      key={tool}
                                      className={`text-xs px-2 py-0.5 rounded-full font-medium ${info.color}`}
                                    >
                                      {info.icon} {info.label}
                                    </span>
                                  ) : (
                                    <span key={tool} className="text-xs px-2 py-0.5 bg-gray-200 text-gray-600 rounded-full">
                                      {tool}
                                    </span>
                                  );
                                })}
                              </div>
                            </div>
                          )}

                          {/* 예산 추천 */}
                          {(msg.budgetRecommendations?.length || 0) > 0 && (
                            <div>
                              <p className="text-xs font-medium text-gray-500 mb-1.5 flex items-center gap-1">
                                <DollarSign className="w-3 h-3" />
                                예산 조정 추천
                              </p>
                              <div className="space-y-1">
                                {msg.budgetRecommendations?.map((rec, i) => (
                                  <div key={i} className="flex items-center justify-between text-xs bg-white rounded p-2 border border-gray-200">
                                    <span className="text-gray-700 truncate max-w-[60%]">{rec.campaign}</span>
                                    <div className="flex items-center gap-2">
                                      <span className={`font-medium ${rec.change >= 0 ? 'text-green-600' : 'text-red-600'}`}>
                                        {rec.change >= 0 ? '+' : ''}${rec.change.toLocaleString()}
                                      </span>
                                      <span className="text-gray-400">→ ${rec.recommendedSpend.toLocaleString()}</span>
                                    </div>
                                  </div>
                                ))}
                              </div>
                            </div>
                          )}

                          {/* 핵심 인사이트 */}
                          {(msg.keyInsights?.length || 0) > 0 && (
                            <div>
                              <p className="text-xs font-medium text-gray-500 mb-1.5 flex items-center gap-1">
                                <Lightbulb className="w-3 h-3" />
                                핵심 인사이트
                              </p>
                              <ul className="space-y-1">
                                {msg.keyInsights?.slice(0, 3).map((insight, i) => (
                                  <li key={i} className="text-xs text-gray-600 flex items-start gap-1.5">
                                    <TrendingUp className="w-3 h-3 text-blue-500 mt-0.5 flex-shrink-0" />
                                    {insight}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}

                          {/* 이상 감지 */}
                          {(msg.anomalies?.length || 0) > 0 && (
                            <div>
                              <p className="text-xs font-medium text-gray-500 mb-1.5 flex items-center gap-1">
                                <AlertTriangle className="w-3 h-3 text-red-500" />
                                이상 감지
                              </p>
                              <ul className="space-y-1">
                                {msg.anomalies?.slice(0, 2).map((anomaly, i) => (
                                  <li key={i} className="text-xs text-red-600 bg-red-50 rounded p-1.5">
                                    {anomaly}
                                  </li>
                                ))}
                              </ul>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  )}

                  {/* 타임스탬프 */}
                  <span className="text-[10px] text-gray-400">
                    {msg.timestamp.toLocaleTimeString('ko-KR', { hour: '2-digit', minute: '2-digit' })}
                  </span>
                </>
              )}
            </div>
          </div>
        ))}
        <div ref={messagesEndRef} />
      </div>

      {/* 빠른 질문 버튼 */}
      {showQuickQ && messages.length <= 1 && (
        <div className="px-4 pb-2 flex-shrink-0">
          <p className="text-xs text-gray-500 mb-2">💡 빠른 질문</p>
          <div className="flex flex-wrap gap-2">
            {QUICK_QUESTIONS.map((q) => (
              <button
                key={q}
                onClick={() => sendMessage(q)}
                className="text-xs px-3 py-1.5 bg-indigo-50 text-indigo-700 border border-indigo-200 rounded-full hover:bg-indigo-100 transition-colors text-left"
              >
                {q}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* 입력창 */}
      <div className="px-4 py-3 border-t border-gray-200 bg-gray-50 flex-shrink-0">
        <div className="flex gap-3 items-end">
          <textarea
            ref={inputRef}
            value={inputValue}
            onChange={(e) => setInputValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="예산, 트렌드, ROI에 대해 질문하세요... (Enter: 전송, Shift+Enter: 줄바꿈)"
            className="flex-1 resize-none rounded-xl border border-gray-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-indigo-500 focus:border-transparent bg-white min-h-[44px] max-h-[120px]"
            rows={1}
            disabled={isLoading}
          />
          <div className="flex flex-col gap-1.5">
            <button
              onClick={() => sendMessage(inputValue)}
              disabled={!inputValue.trim() || isLoading}
              className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center hover:bg-indigo-700 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              {isLoading ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Send className="w-4 h-4" />
              )}
            </button>
            <button
              onClick={() => {
                setMessages([messages[0]]);
                setShowQuickQ(true);
              }}
              className="w-10 h-10 rounded-xl bg-gray-200 text-gray-600 flex items-center justify-center hover:bg-gray-300 transition-colors"
              title="대화 초기화"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>
        </div>
        <p className="text-[10px] text-gray-400 mt-1.5 text-center">
          EDMOND Agent가 ML 예측, 최적화, 트렌드 분석 도구를 자율 실행합니다
        </p>
      </div>
    </div>
  );
}
