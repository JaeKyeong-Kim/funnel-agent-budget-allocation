import { AlertCircle, Brain, TrendingDown, TrendingUp, Calendar, FileText, BarChart3, ChevronDown, ChevronUp } from 'lucide-react';
import { CampaignData, LLMOutput, ScenarioInsight } from '../types';
import { useState } from 'react';

interface Props {
  analysis?: LLMOutput;
  fallbackData?: CampaignData[];
  detailed?: boolean;
  scenarioInsights?: ScenarioInsight[];
}

export function LLMExplanation({ analysis, fallbackData = [], detailed = false, scenarioInsights = [] }: Props) {
  const [showReferences, setShowReferences] = useState(false);
  const resolvedAnalysis = analysis ?? generateFallbackAnalysis(fallbackData);

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 bg-gradient-to-r from-purple-50 to-blue-50">
        <div className="flex items-center gap-2 mb-1">
          <Brain className="w-5 h-5 text-purple-600" />
          <h2 className="text-gray-900">LLM Explanation (by EDMOND AI)</h2>
        </div>
        <p className="text-gray-600">
          <span className="font-semibold">Expert Decision Model for Optimization and Narrative Discovery</span> - 
          Forward-looking insights combining ML predictions with holiday, seasonal, and news intelligence
        </p>
      </div>

      <div className="p-6 space-y-6">
        {/* Collapsible References Section - Small and at the top */}
        {((resolvedAnalysis.referencedTrends && resolvedAnalysis.referencedTrends.length > 0) || 
          (resolvedAnalysis.evidenceSources && resolvedAnalysis.evidenceSources.length > 0)) && (
          <button
            onClick={() => setShowReferences(!showReferences)}
            className="w-full text-left p-3 bg-purple-50 hover:bg-purple-100 rounded-lg border border-purple-200 transition-colors"
          >
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-2 text-sm font-medium text-purple-700">
                <FileText className="w-4 h-4" />
                <span>📚 View Referenced Trends, News & Holiday Info</span>
                <span className="text-xs text-purple-600">
                  ({(resolvedAnalysis.referencedTrends?.length || 0) + (resolvedAnalysis.evidenceSources?.length || 0)} items)
                </span>
              </div>
              {showReferences ? (
                <ChevronUp className="w-4 h-4 text-purple-600" />
              ) : (
                <ChevronDown className="w-4 h-4 text-purple-600" />
              )}
            </div>
          </button>
        )}

        {showReferences && (
          <div className="space-y-4 animate-in slide-in-from-top">
            {resolvedAnalysis.referencedTrends && resolvedAnalysis.referencedTrends.length > 0 && (
              <section className="p-4 bg-purple-50 rounded-lg border border-purple-200">
                <h3 className="text-gray-900 mb-3 flex items-center gap-2">
                  <TrendingUp className="w-4 h-4 text-purple-600" />
                  Referenced Market Trends & News
                </h3>
                <div className="space-y-3">
                  {resolvedAnalysis.referencedTrends.map((trend, idx) => (
                    <div key={idx} className="p-4 bg-white rounded-lg border border-purple-200 shadow-sm">
                      <div className="flex items-start justify-between mb-2">
                        <div className="flex-1">
                          <div className="flex items-center gap-2 mb-1">
                            <span
                              className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                                trend.type === 'seasonal'
                                  ? 'bg-orange-100 text-orange-700'
                                  : trend.type === 'news'
                                  ? 'bg-blue-100 text-blue-700'
                                  : 'bg-green-100 text-green-700'
                              }`}
                            >
                              {trend.type.toUpperCase()}
                            </span>
                            <h4 className="font-semibold text-gray-900 text-sm">{trend.title}</h4>
                          </div>
                          <p className="text-gray-700 text-sm leading-relaxed">{trend.description}</p>
                        </div>
                        <div className="text-right ml-4">
                          <div className="text-xs text-gray-500">Relevance</div>
                          <div className="text-lg font-bold text-purple-600">
                            {(trend.relevance * 100).toFixed(0)}%
                          </div>
                        </div>
                      </div>
                      <div className="flex items-center justify-between text-xs text-gray-500 mt-2 pt-2 border-t">
                        <span>Source: {trend.source}</span>
                        <span>{new Date(trend.timestamp).toLocaleString()}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {resolvedAnalysis.evidenceSources && resolvedAnalysis.evidenceSources.length > 0 && (
              <section className="p-4 bg-gray-50 rounded-lg border border-gray-200">
                <h3 className="text-gray-900 mb-3 flex items-center gap-2">
                  <FileText className="w-4 h-4 text-gray-600" />
                  Evidence & Data Sources
                </h3>
                <div className="space-y-3">
                  {resolvedAnalysis.evidenceSources.map((evidence, idx) => (
                    <div key={idx} className="p-3 bg-white rounded border border-gray-200">
                      <div className="flex items-center justify-between mb-2">
                        <div className="flex items-center gap-2">
                          <BarChart3 className="w-3 h-3 text-gray-500" />
                          <span className="text-xs font-medium text-gray-600 uppercase">{evidence.type}</span>
                        </div>
                        <span
                          className={`px-2 py-0.5 rounded text-xs ${
                            evidence.confidence === 'high'
                              ? 'bg-green-100 text-green-700'
                              : evidence.confidence === 'medium'
                              ? 'bg-yellow-100 text-yellow-700'
                              : 'bg-gray-100 text-gray-600'
                          }`}
                        >
                          {evidence.confidence} confidence
                        </span>
                      </div>
                      <p className="text-gray-700 text-sm mb-1">{evidence.description}</p>
                      <div className="flex items-center justify-between text-xs text-gray-500">
                        <span>Source: {evidence.source.replace(/_/g, ' ')}</span>
                        {evidence.linkedInsight && (
                          <span className="italic">→ {evidence.linkedInsight}</span>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              </section>
            )}
          </div>
        )}

        <div className="p-4 bg-gradient-to-br from-purple-50 to-blue-50 rounded-lg border border-purple-200">
          <h3 className="text-gray-900 mb-2 flex items-center gap-2">
            <Brain className="w-4 h-4 text-purple-600" />
            Strategic Summary & Future Outlook
          </h3>
          <p className="text-gray-700">{resolvedAnalysis.summary}</p>
          {resolvedAnalysis.generatedAt && (
            <p className="text-xs text-gray-500 mt-2">Generated at: {new Date(resolvedAnalysis.generatedAt).toLocaleString()}</p>
          )}
        </div>
        {(resolvedAnalysis.forwardLook || scenarioInsights.length > 0) && (
          <div className="p-4 bg-indigo-50 rounded-lg border border-indigo-200">
            <h3 className="text-gray-900 mb-2 flex items-center gap-2">
              <Calendar className="w-4 h-4 text-indigo-600" />
              Holiday & Scenario Outlook
            </h3>
            <p className="text-gray-700">{resolvedAnalysis.forwardLook || 'No seasonal signals highlighted yet.'}</p>
            {scenarioInsights.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {scenarioInsights.slice(-3).map((insight) => (
                  <span
                    key={insight.id}
                    className={`px-3 py-1 rounded-full text-xs ${
                      insight.category === 'holiday'
                        ? 'bg-red-50 text-red-700'
                        : insight.category === 'news'
                        ? 'bg-blue-50 text-blue-700'
                        : insight.category === 'season'
                        ? 'bg-green-50 text-green-700'
                        : 'bg-gray-100 text-gray-700'
                    }`}
                  >
                    {insight.category.toUpperCase()}: {insight.text.substring(0, 80)}
                    {insight.text.length > 80 ? '…' : ''}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        <section className="space-y-4">
          <h3 className="text-gray-900">Top Performers</h3>
          {resolvedAnalysis.topPerformers.map((item) => (
            <div key={item.campaign} className="p-4 rounded-lg border border-green-200 bg-green-50">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-green-700">
                  <TrendingUp className="w-4 h-4" />
                  <span className="font-medium">{item.campaign}</span>
                </div>
                <span className="text-sm text-green-700">{item.recommendation}</span>
              </div>
              <p className="text-gray-700 mt-2">{item.reason}</p>
            </div>
          ))}
        </section>

        <section className="space-y-4">
          <h3 className="text-gray-900">Risky Segments</h3>
          {resolvedAnalysis.riskySegments.map((item) => (
            <div key={item.campaign} className="p-4 rounded-lg border border-red-200 bg-red-50">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2 text-red-700">
                  <TrendingDown className="w-4 h-4" />
                  <span className="font-medium">{item.campaign}</span>
                </div>
                <span className="text-sm text-red-700 uppercase">{item.risk}</span>
              </div>
              <p className="text-gray-700 mt-2">{item.reason}</p>
              <p className="text-gray-900 mt-1">Recommended Action: {item.mitigation}</p>
            </div>
          ))}
        </section>

        {resolvedAnalysis.budgetRecommendations.length > 0 && (
          <section className="space-y-3">
            <h3 className="text-gray-900 font-semibold text-lg">💰 Budget Reallocation Proposals</h3>
            {resolvedAnalysis.budgetRecommendations.map((rec, idx) => (
              <div key={`${rec.fromCampaign}-${idx}`} className="p-5 rounded-lg border border-blue-200 bg-gradient-to-br from-blue-50 to-indigo-50 shadow-sm">
                <div className="flex items-start justify-between mb-3">
                  <div className="flex-1">
                    <p className="text-gray-900 font-medium text-base">
                      <span className="text-red-600">📉 {rec.fromCampaign}</span>
                      {' → '}
                      <span className="text-green-600">📈 {rec.toCampaign}</span>
                    </p>
                    <p className="text-xl font-bold text-blue-700 mt-1">
                      ${rec.amount?.toLocaleString()} transfer
                    </p>
                  </div>
                  <div className="text-right">
                    <div className="text-sm text-gray-600">Expected Impact</div>
                    <div className="text-lg font-semibold text-green-600">
                      +{rec.expectedROIGain?.toFixed(1)}% ROI
                    </div>
                  </div>
                </div>
                <div className="bg-white/60 rounded p-3 mb-3">
                  <p className="text-gray-700 text-sm leading-relaxed">
                    <span className="font-semibold text-gray-900">Rationale:</span> {rec.reasoning}
                  </p>
                </div>
                {rec.referencedTrends && rec.referencedTrends.length > 0 && (
                  <div className="flex flex-wrap gap-2 mt-2">
                    <span className="text-xs text-gray-600 font-medium">Referenced Trends:</span>
                    {rec.referencedTrends.map((trend, tIdx) => (
                      <span
                        key={tIdx}
                        className="px-2 py-1 bg-purple-100 text-purple-700 rounded-full text-xs font-medium"
                      >
                        🔍 {trend}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </section>
        )}

        {resolvedAnalysis.anomalies.length > 0 && (
          <section className="p-4 bg-yellow-50 rounded-lg border border-yellow-200">
            <h3 className="text-gray-900 mb-2 flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-yellow-600" />
              Anomaly Detection
            </h3>
            <ul className="space-y-1 text-gray-700">
              {resolvedAnalysis.anomalies.map((anomaly, idx) => (
                <li key={idx}>• {anomaly}</li>
              ))}
            </ul>
          </section>
        )}

        <section className="p-4 bg-blue-50 rounded-lg border border-blue-200">
          <h3 className="text-gray-900 mb-2">Key Insights</h3>
          <ul className="space-y-1 text-gray-700">
            {resolvedAnalysis.keyInsights.map((insight, idx) => (
              <li key={idx}>• {insight}</li>
            ))}
          </ul>
        </section>

        {detailed && fallbackData.length > 0 && (
          <section className="text-sm text-gray-500">
            <p>Data points: {fallbackData.length} campaigns</p>
          </section>
        )}
      </div>
    </div>
  );
}

function generateFallbackAnalysis(data: CampaignData[]): LLMOutput {
  if (!data.length) {
    return {
      summary: 'Insufficient data to generate analysis.',
      topPerformers: [],
      riskySegments: [],
      budgetRecommendations: [],
      anomalies: [],
      keyInsights: [],
      generatedAt: new Date().toISOString(),
    };
  }

  const sorted = [...data].sort((a, b) => b.roi - a.roi);
  const top = sorted.slice(0, 3).map((item) => ({
    campaign: item.campaign,
    reason: `ROI ${item.roi.toFixed(2)}x / CTR ${item.ctr}%`,
    recommendation: 'Consider 10% budget increase',
  }));

  const risky = sorted.slice(-3).map((item) => ({
    campaign: item.campaign,
    risk: (item.roi < 1 ? 'high' : 'medium') as 'low' | 'medium' | 'high',
    reason: `ROI ${item.roi.toFixed(2)}x / CVR ${item.cvr}%`,
    mitigation: 'Requires audience retargeting and creative refresh',
  }));

  return {
    summary: 'Unable to fetch EDMOND analysis - generated local metric-based summary.',
    topPerformers: top,
    riskySegments: risky,
    budgetRecommendations: [],
    anomalies: [],
    keyInsights: [
      'Temporary insights based on dataset analysis.',
      'Check backend EDMOND API for latest intelligent analysis.',
    ],
    generatedAt: new Date().toISOString(),
  };
}
