from __future__ import annotations

from datetime import datetime
from typing import List, Literal, Optional

from pydantic import BaseModel, Field


class SegmentLock(BaseModel):
  segment: str
  locked: bool = True


class GeoRequirement(BaseModel):
  region: str
  minShare: float = Field(ge=0, le=100)


class ChannelLimit(BaseModel):
  channel: str
  maxSpend: float = Field(ge=0)


class ConstraintPayload(BaseModel):
  minSpendPerCampaign: float = Field(ge=0)
  maxTotalBudget: float = Field(ge=0)
  segmentLocks: List[SegmentLock] = Field(default_factory=list)
  geoRequirements: List[GeoRequirement] = Field(default_factory=list)
  ctrThreshold: float = Field(default=0.5, ge=0)
  channelLimits: List[ChannelLimit] = Field(default_factory=list)


class CampaignRecord(BaseModel):
  id: str
  week: str
  campaign: str
  segment: str
  channel: str
  region: str
  status: Literal["active", "paused", "archived"]
  lastUpdated: datetime

  # Actual performance
  actualSpend: float
  actualImpressions: int
  actualClicks: int
  actualConversions: float
  actualConversionValue: float

  # Derived metrics for UI compatibility
  spend: float
  impressions: int
  clicks: int
  conversions: float
  conversionValue: float
  roi: float
  roas: float
  ctr: float
  cvr: float

  # Recommendations / predictions
  recommendedSpend: float
  recommendedChange: float
  predictedROI: Optional[float] = None
  predictedROAS: Optional[float] = None
  confidenceScore: Optional[float] = None
  holidayEffect: Optional[dict] = None
  trendEffect: Optional[dict] = None


class SummaryMetrics(BaseModel):
  totalSpend: float
  totalImpressions: int
  totalClicks: int
  totalConversions: float
  totalConversionValue: float
  avgROI: float
  avgROAS: float


class FlowStepMetadata(BaseModel):
  startTime: Optional[str] = None
  endTime: Optional[str] = None
  errorMessage: Optional[str] = None
  retryCount: Optional[int] = 0


class FlowStatus(BaseModel):
  week: Optional[str] = None
  dataIngestion: Literal["pending", "in-progress", "complete", "error"]
  mlPrediction: Literal["pending", "in-progress", "complete", "error"]
  llmExplanation: Literal["pending", "in-progress", "complete", "error"]
  constraintApplication: Literal["pending", "in-progress", "complete", "error"]
  optimization: Literal["pending", "in-progress", "complete", "error"]
  humanApproval: Literal["pending", "in-progress", "complete", "error"]
  metadata: dict = Field(default_factory=dict)


class HistoryEntry(BaseModel):
  id: str
  week: str
  timestamp: str
  user: str
  action: str
  changes: str
  roiChange: Optional[str] = None


class LLMRecommendation(BaseModel):
  fromCampaign: Optional[str] = None
  toCampaign: Optional[str] = None
  amount: Optional[float] = None
  expectedROIGain: Optional[float] = None
  reasoning: Optional[str] = None


class LLMTopPerformer(BaseModel):
  campaign: str
  reason: str
  recommendation: str


class LLMRiskySegment(BaseModel):
  campaign: str
  risk: Literal["low", "medium", "high"]
  reason: str
  mitigation: str


class LLMAnalysis(BaseModel):
  summary: str
  topPerformers: List[LLMTopPerformer]
  riskySegments: List[LLMRiskySegment]
  budgetRecommendations: List[LLMRecommendation]
  anomalies: List[str]
  keyInsights: List[str]
  generatedAt: str
  forwardLook: Optional[str] = None


class ScenarioInsight(BaseModel):
  id: str
  text: str
  category: Literal["holiday", "season", "news", "custom"]
  source: Literal["system", "user"]
  createdAt: str
  applied: bool = False


class ScenarioPlanMetrics(BaseModel):
  label: str
  spend: float
  conversions: float
  conversionValue: float
  roi: float
  roas: float


class ScenarioReview(BaseModel):
  plans: List[ScenarioPlanMetrics]
  legend: List[str]
  llmComment: str
  lastUpdated: str


class WeekSummary(BaseModel):
  week: str
  startDate: str
  endDate: str
  totalSpend: float
  totalConversions: float
  totalConversionValue: float
  status: Literal["planning", "active", "completed", "archived"]


class WeekSnapshot(BaseModel):
  week: str
  campaigns: List[CampaignRecord]
  summary: SummaryMetrics
  constraints: ConstraintPayload
  flowStatus: FlowStatus
  history: List[HistoryEntry]
  llmAnalysis: LLMAnalysis
  optimizationCount: int
  scenarioInsights: List[ScenarioInsight]
  scenarioReview: ScenarioReview
  weekTrends: List[dict] = Field(default_factory=list)
  forecastedNextWeek: Optional[dict] = None
  holidayContext: Optional[dict] = None
  trendSignal: Optional[dict] = None


class WeeksResponse(BaseModel):
  weeks: List[WeekSummary]
  defaultWeek: str


class PredictRequest(BaseModel):
  campaigns: List[dict]
  historicalWeeks: int = 12


class PredictResponse(BaseModel):
  predictions: List[dict]
  modelMetadata: dict


class OptimizationResult(BaseModel):
  optimizedCampaigns: List[CampaignRecord]
  totalMetrics: dict
  constraintNotes: List[str]
  flowStatus: FlowStatus
  historyEntry: HistoryEntry
  optimizationCount: int
  llmAnalysis: LLMAnalysis
  scenarioInsights: List[ScenarioInsight]
  scenarioReview: ScenarioReview


class OptimizeRequest(BaseModel):
  constraints: ConstraintPayload


class ScenarioInsightRequest(BaseModel):
  text: str
  category: Literal["holiday", "season", "news", "custom"] = "custom"


class ScenarioUpdateResponse(BaseModel):
  scenarioInsights: List[ScenarioInsight]
  scenarioReview: ScenarioReview
  llmAnalysis: LLMAnalysis


class ApproveRequest(BaseModel):
  approved: bool
  notes: Optional[str] = None


class ApprovalResponse(BaseModel):
  flowStatus: FlowStatus
  historyEntry: HistoryEntry


# ---------------------------------------------------------------------------
# Agent Chat 스키마
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
  role: Literal["user", "assistant"]
  content: str
  timestamp: Optional[str] = None


class ChatRequest(BaseModel):
  week: str
  message: str
  constraints: Optional[ConstraintPayload] = None
  history: List[ChatMessage] = Field(default_factory=list)


class ChatResponse(BaseModel):
  reply: str
  agentMeta: dict = Field(default_factory=dict)
  toolsUsed: List[str] = Field(default_factory=list)
  iterations: int = 0
  budgetRecommendations: List[dict] = Field(default_factory=list)
  keyInsights: List[str] = Field(default_factory=list)
  anomalies: List[str] = Field(default_factory=list)
