export interface CampaignData {
  id: string;
  week: string;
  campaign: string;
  segment: string;
  channel: string;
  region: string;
  status: 'active' | 'paused' | 'archived';
  lastUpdated: string;
  spend: number;
  impressions: number;
  clicks: number;
  conversions: number;
  conversionValue: number;
  roi: number;
  roas: number;
  ctr: number;
  cvr: number;
  recommendedSpend: number;
  recommendedChange: number;
  actualSpend: number;
  actualImpressions: number;
  actualClicks: number;
  actualConversions: number;
  actualConversionValue: number;
  predictedROI?: number;
  predictedROAS?: number;
  confidenceScore?: number;
  holidayEffect?: HolidayEffect;
  trendEffect?: TrendEffect;
}

export interface TrendEffect {
  roiMultiplier: number;
  spendMultiplier: number;
  avgRelevance: number;
  topSource: 'newsapi' | 'google_rss' | 'rule_based';
  citations: string[];
}

export interface HolidayEffect {
  holiday: string;
  daysAway: number;
  phase: 'retargeting' | 'conversion' | 'awareness' | 'pre_planning' | 'post_event' | 'standard';
  demandMultiplier: number;
  cpmMultiplier: number;
  roiMultiplier: number;
  categoryRelevance: number;
  citations: string[];
}

export interface HolidayContext {
  name: string;
  date: string;
  impact: string;
  daysAway: number;
}

export interface ConstraintSettings {
  minSpendPerCampaign: number;
  maxTotalBudget: number;
  targetROI?: number;
  segmentLocks: Array<{ segment: string; locked: boolean }>;
  geoRequirements: Array<{ region: string; minShare: number }>;
  ctrThreshold: number;
  channelLimits: Array<{ channel: string; maxSpend: number }>;
}

export interface FlowStatus {
  week?: string;
  dataIngestion: 'pending' | 'in-progress' | 'complete' | 'error';
  mlPrediction: 'pending' | 'in-progress' | 'complete' | 'error';
  llmExplanation: 'pending' | 'in-progress' | 'complete' | 'error';
  constraintApplication: 'pending' | 'in-progress' | 'complete' | 'error';
  optimization: 'pending' | 'in-progress' | 'complete' | 'error';
  humanApproval: 'pending' | 'in-progress' | 'complete' | 'error';
  metadata?: Record<string, { startTime?: string; endTime?: string }>;
}

export interface HistoryEntry {
  id: string;
  week: string;
  timestamp: string;
  user: string;
  action: string;
  changes: string;
  roiChange?: string;
}

export interface LLMOutput {
  summary: string;
  topPerformers: {
    campaign: string;
    reason: string;
    recommendation: string;
  }[];
  riskySegments: {
    campaign: string;
    risk: 'low' | 'medium' | 'high';
    reason: string;
    mitigation: string;
  }[];
  budgetRecommendations: {
    fromCampaign?: string;
    toCampaign?: string;
    amount?: number;
    expectedROIGain?: number;
    reasoning?: string;
    referencedTrends?: string[];
  }[];
  anomalies: string[];
  keyInsights: string[];
  evidenceSources?: {
    type: string;
    description: string;
    confidence: 'high' | 'medium' | 'low';
    source: string;
    linkedInsight?: string;
  }[];
  referencedTrends?: {
    type: string;
    title: string;
    description: string;
    source: string;
    relevance: number;
    timestamp: string;
  }[];
  generatedAt: string;
  forwardLook?: string;
}

export interface WeekSummary {
  week: string;
  startDate: string;
  endDate: string;
  totalSpend: number;
  totalConversions: number;
  totalConversionValue: number;
  status: 'planning' | 'active' | 'completed' | 'archived';
}

export interface ScenarioInsight {
  id: string;
  text: string;
  category: 'holiday' | 'season' | 'news' | 'custom';
  source: 'system' | 'user';
  createdAt: string;
  applied: boolean;
}

export interface ScenarioPlanMetrics {
  label: string;
  spend: number;
  conversions: number;
  conversionValue: number;
  roi: number;
  roas: number;
}

export interface ScenarioReview {
  plans: ScenarioPlanMetrics[];
  legend: string[];
  llmComment: string;
  lastUpdated: string;
}

// ---------------------------------------------------------------------------
// W+1 예측 주차 타입 (Forecasted Next Week)
// ---------------------------------------------------------------------------

/** 예측 캠페인: CampaignData + 예측 메타데이터 */
export interface ForecastedCampaign extends CampaignData {
  forecastConfidence: number;   // 0-1: 예측 신뢰도
  forecastMethod: string;        // 'linear_trend', 'seasonal' 등
  trendGrowth: number;           // ROI 추세 성장률 (소수)
  seasonalFactor: number;        // 계절 조정 계수
}

/** 예측 주차 전체 결과 */
export interface ForecastedWeekData {
  targetWeek: string;            // 예측 대상 주차 (예: '2025-W44')
  campaigns: ForecastedCampaign[];
  summary: {
    totalPredictedSpend: number;
    totalPredictedRevenue: number;
    avgPredictedROI: number;
    avgForecastConfidence: number;
  };
  metadata: {
    avgConfidence: number;
    lookbackPeriod: number;
    basedOnWeeks: string[];
    generatedAt: string;
  };
  optimized?: boolean;           // data_loader에서 optimizer를 돌렸으면 true
}
