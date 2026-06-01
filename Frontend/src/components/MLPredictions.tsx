import { useEffect, useMemo, useState } from 'react';
import { TrendingUp, TrendingDown, Minus, Sparkles, BookOpen, ChevronDown, ChevronUp } from 'lucide-react';
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, LineChart, Line } from 'recharts';
import { CampaignData, HolidayContext } from '../types';
import { PaginationControls, SortableHeader } from './TableControls';

interface Props {
  data: CampaignData[];
  detailed?: boolean;
  holidayContext?: HolidayContext | null;
  trendSignal?: {
    roiMultiplier: number;
    spendMultiplier: number;
    avgRelevance: number;
    topSource: string;
    signalCount: number;
    citations: string[];
  } | null;
}

export function MLPredictions({ data, detailed = false, holidayContext, trendSignal }: Props) {
  const [showCitations, setShowCitations] = useState(false);
  const [showTrendCitations, setShowTrendCitations] = useState(false);
  // Calculate prediction accuracy by comparing predicted vs actual
  const calculatePredictionAccuracy = () => {
    if (data.length === 0) return null;
    
    let totalError = 0;
    let validPredictions = 0;
    
    data.forEach((row) => {
      // Compare predictedROI with actual ROI
      if (row.predictedROI && row.roi) {
        const error = Math.abs(row.predictedROI - row.roi) / Math.max(row.roi, 0.01);
        totalError += error;
        validPredictions++;
      }
    });
    
    if (validPredictions === 0) return null;
    
    const avgError = totalError / validPredictions;
    const accuracy = Math.max(0, (1 - avgError) * 100);
    
    return {
      accuracy: accuracy,
      mape: avgError * 100, // Mean Absolute Percentage Error
      predictedCount: validPredictions,
      totalCount: data.length,
    };
  };

  const accuracyMetrics = calculatePredictionAccuracy();

  const predictions = data.map((row) => {
    const elasticity = calculateElasticity(row);
    const marginalRevenue = calculateMarginalRevenue(row);
    const confidence = calculateConfidence(row);

    return {
      ...row,
      elasticity,
      marginalRevenue,
      confidence,
      expectedROI: row.roi * (1 + (row.recommendedChange / 100) * 0.85),
      expectedROAS: row.roas * (1 + (row.recommendedChange / 100) * 0.85),
    };
  });

  const chartData = predictions.map((p) => ({
    name: p.campaign.substring(0, 15),
    'Current ROI': p.roi,
    'Expected ROI': parseFloat(p.expectedROI.toFixed(2)),
    'Current ROAS': p.roas,
    'Expected ROAS': parseFloat(p.expectedROAS.toFixed(2)),
    elasticity: p.elasticity,
  }));

  const PAGE_SIZE = 10;
  const [page, setPage] = useState(1);
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: 'asc' | 'desc' }>({
    key: 'expectedROI',
    direction: 'desc',
  });
  const sorterMap: Record<string, (row: typeof predictions[number]) => number> = {
    roi: (row) => row.roi,
    expectedROI: (row) => row.expectedROI,
    elasticity: (row) => row.elasticity,
    marginalRevenue: (row) => row.marginalRevenue,
    recommendedChange: (row) => row.recommendedChange,
  };
  const sortedRows = useMemo(() => {
    const sorter = sorterMap[sortConfig.key];
    if (!sorter) return [...predictions];
    return [...predictions].sort((a, b) => {
      const aVal = sorter(a);
      const bVal = sorter(b);
      return sortConfig.direction === 'asc' ? aVal - bVal : bVal - aVal;
    });
  }, [predictions, sortConfig]);
  const totalPages = Math.max(1, Math.ceil(sortedRows.length / PAGE_SIZE));
  const pagedRows = sortedRows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  useEffect(() => {
    setPage(1);
  }, [data, sortConfig.key]);
  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);
  const handleSort = (key: string) => {
    setSortConfig((prev) =>
      prev.key === key ? { key, direction: prev.direction === 'asc' ? 'desc' : 'asc' } : { key, direction: 'desc' },
    );
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200 bg-gradient-to-r from-blue-50 to-cyan-50">
        <div className="flex items-center gap-2 mb-1">
          <TrendingUp className="w-5 h-5 text-blue-600" />
          <h2 className="text-gray-900">ML Prediction Results</h2>
        </div>
        <p className="text-gray-600">
          Historical data analysis using 2-Week Window Linear Regression + Elasticity Correction
        </p>
      </div>

      <div className="p-6 space-y-6">
        {/* ── Holiday Effect Academic Model Banner ── */}
        {holidayContext && (() => {
          // Find first campaign with holidayEffect to get multipliers
          const sampleEffect = data.find(c => c.holidayEffect)?.holidayEffect;
          if (!sampleEffect) return null;
          const phaseLabel: Record<string, string> = {
            retargeting: 'Retargeting Phase',
            conversion: 'Conversion Phase',
            awareness: 'Awareness Phase',
            pre_planning: 'Pre-Planning Phase',
            post_event: 'Post-Event Phase',
            standard: 'Standard',
          };
          const phaseColor: Record<string, string> = {
            retargeting: 'bg-orange-100 text-orange-800',
            conversion: 'bg-green-100 text-green-800',
            awareness: 'bg-blue-100 text-blue-800',
            pre_planning: 'bg-purple-100 text-purple-800',
            post_event: 'bg-gray-100 text-gray-700',
            standard: 'bg-gray-100 text-gray-700',
          };
          return (
            <div className="rounded-lg border-2 border-amber-300 bg-gradient-to-br from-amber-50 to-orange-50 overflow-hidden">
              {/* Header */}
              <div className="px-5 py-4 flex items-center gap-3">
                <Sparkles className="w-5 h-5 text-amber-600 shrink-0" />
                <div className="flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-semibold text-gray-900">
                      🎃 Holiday Effect Active — {holidayContext.name}
                    </h3>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${phaseColor[sampleEffect.phase] ?? 'bg-gray-100 text-gray-700'}`}>
                      {phaseLabel[sampleEffect.phase] ?? sampleEffect.phase}
                    </span>
                    <span className="text-xs text-gray-500">{sampleEffect.daysAway}d away · {holidayContext.date}</span>
                  </div>
                  <p className="text-sm text-gray-600 mt-0.5">{holidayContext.impact}</p>
                </div>
              </div>

              {/* Multiplier metrics */}
              <div className="px-5 pb-4 grid grid-cols-2 md:grid-cols-4 gap-3">
                <div className="bg-white rounded-lg p-3 shadow-sm text-center">
                  <p className="text-xs text-gray-500 mb-1">ROI Multiplier</p>
                  <p className="text-2xl font-bold text-amber-600">×{sampleEffect.roiMultiplier.toFixed(4)}</p>
                  <p className="text-xs text-gray-400">Tellis (2004)</p>
                </div>
                <div className="bg-white rounded-lg p-3 shadow-sm text-center">
                  <p className="text-xs text-gray-500 mb-1">Demand Lift</p>
                  <p className="text-2xl font-bold text-green-600">+{((sampleEffect.demandMultiplier - 1) * 100).toFixed(0)}%</p>
                  <p className="text-xs text-gray-400">Blattberg & Briesch (2012)</p>
                </div>
                <div className="bg-white rounded-lg p-3 shadow-sm text-center">
                  <p className="text-xs text-gray-500 mb-1">CPM Inflation</p>
                  <p className="text-2xl font-bold text-red-500">+{((sampleEffect.cpmMultiplier - 1) * 100).toFixed(0)}%</p>
                  <p className="text-xs text-gray-400">Goldfarb & Tucker (2011)</p>
                </div>
                <div className="bg-white rounded-lg p-3 shadow-sm text-center">
                  <p className="text-xs text-gray-500 mb-1">Category Relevance</p>
                  <p className="text-2xl font-bold text-purple-600">{sampleEffect.categoryRelevance.toFixed(2)}</p>
                  <p className="text-xs text-gray-400">Ailawadi et al. (2009)</p>
                </div>
              </div>

              {/* Academic Citations (collapsible) */}
              <div className="border-t border-amber-200">
                <button
                  onClick={() => setShowCitations(v => !v)}
                  className="w-full flex items-center gap-2 px-5 py-3 text-sm font-medium text-amber-800 hover:bg-amber-100 transition-colors"
                >
                  <BookOpen className="w-4 h-4" />
                  Academic Citations ({sampleEffect.citations.length} papers)
                  {showCitations ? <ChevronUp className="w-4 h-4 ml-auto" /> : <ChevronDown className="w-4 h-4 ml-auto" />}
                </button>
                {showCitations && (
                  <ul className="px-5 pb-4 space-y-2">
                    {sampleEffect.citations.map((cite, i) => {
                      const [ref, ...rest] = cite.split(':');
                      return (
                        <li key={i} className="flex gap-2 text-sm">
                          <span className="shrink-0 w-5 h-5 rounded-full bg-amber-200 text-amber-800 text-xs flex items-center justify-center font-bold">{i + 1}</span>
                          <span><strong className="text-gray-800">{ref}:</strong><span className="text-gray-600">{rest.join(':')}</span></span>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>
          );
        })()}

        {/* ── Trend / News Signal Banner ── */}
        {trendSignal && trendSignal.roiMultiplier > 1.001 && (() => {
          const sourceLabel: Record<string, string> = {
            newsapi:    '📰 NewsAPI (Real Articles)',
            google_rss: '📡 Google News RSS',
            rule_based: '📅 Seasonal Pattern (Rule-based)',
          };
          const sourceColor: Record<string, string> = {
            newsapi:    'bg-blue-100 text-blue-800',
            google_rss: 'bg-cyan-100 text-cyan-800',
            rule_based: 'bg-gray-100 text-gray-700',
          };
          return (
            <div className="rounded-lg border-2 border-blue-200 bg-gradient-to-br from-blue-50 to-indigo-50 overflow-hidden">
              <div className="px-5 py-4 flex items-center gap-3">
                <TrendingUp className="w-5 h-5 text-blue-600 shrink-0" />
                <div className="flex-1">
                  <div className="flex items-center gap-2 flex-wrap">
                    <h3 className="font-semibold text-gray-900">📊 Market Signal Active</h3>
                    <span className={`text-xs px-2 py-0.5 rounded-full font-medium ${sourceColor[trendSignal.topSource] ?? 'bg-gray-100 text-gray-700'}`}>
                      {sourceLabel[trendSignal.topSource] ?? trendSignal.topSource}
                    </span>
                    <span className="text-xs text-gray-500">{trendSignal.signalCount} signals · avg relevance {(trendSignal.avgRelevance * 100).toFixed(0)}%</span>
                  </div>
                  <p className="text-sm text-gray-600 mt-0.5">
                    Category news & seasonal patterns are raising ad elasticity — ROI forecasts adjusted upward.
                  </p>
                </div>
              </div>

              <div className="px-5 pb-4 grid grid-cols-2 gap-3">
                <div className="bg-white rounded-lg p-3 shadow-sm text-center">
                  <p className="text-xs text-gray-500 mb-1">ROI Multiplier</p>
                  <p className="text-2xl font-bold text-blue-600">×{trendSignal.roiMultiplier.toFixed(4)}</p>
                  <p className="text-xs text-gray-400">Tellis (2004) · Vakratsas & Ambler (1999)</p>
                </div>
                <div className="bg-white rounded-lg p-3 shadow-sm text-center">
                  <p className="text-xs text-gray-500 mb-1">Spend Headroom +</p>
                  <p className="text-2xl font-bold text-indigo-600">+{((trendSignal.spendMultiplier - 1) * 100).toFixed(1)}%</p>
                  <p className="text-xs text-gray-400">Lodish et al. (1995)</p>
                </div>
              </div>

              <div className="border-t border-blue-200">
                <button
                  onClick={() => setShowTrendCitations(v => !v)}
                  className="w-full flex items-center gap-2 px-5 py-3 text-sm font-medium text-blue-800 hover:bg-blue-100 transition-colors"
                >
                  <BookOpen className="w-4 h-4" />
                  Academic Citations ({trendSignal.citations.length} papers)
                  {showTrendCitations ? <ChevronUp className="w-4 h-4 ml-auto" /> : <ChevronDown className="w-4 h-4 ml-auto" />}
                </button>
                {showTrendCitations && (
                  <ul className="px-5 pb-4 space-y-2">
                    {trendSignal.citations.map((cite, i) => {
                      const [ref, ...rest] = cite.split(':');
                      return (
                        <li key={i} className="flex gap-2 text-sm">
                          <span className="shrink-0 w-5 h-5 rounded-full bg-blue-200 text-blue-800 text-xs flex items-center justify-center font-bold">{i + 1}</span>
                          <span><strong className="text-gray-800">{ref}:</strong><span className="text-gray-600">{rest.join(':')}</span></span>
                        </li>
                      );
                    })}
                  </ul>
                )}
              </div>
            </div>
          );
        })()}

        {/* Prediction Accuracy Section - Top Priority */}
        {accuracyMetrics && (
          <div className="p-5 bg-gradient-to-br from-green-50 to-emerald-50 rounded-lg border-2 border-green-300">
            <h3 className="text-gray-900 mb-3 font-semibold text-lg flex items-center gap-2">
              <TrendingUp className="w-5 h-5 text-green-600" />
              ML Model Performance Validation
            </h3>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              <div className="bg-white p-4 rounded-lg shadow-sm">
                <p className="text-gray-600 text-sm mb-1">Prediction Accuracy</p>
                <p className="text-3xl font-bold text-green-600">
                  {accuracyMetrics.accuracy.toFixed(1)}%
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  Comparing predicted vs actual ROI for current week
                </p>
              </div>
              <div className="bg-white p-4 rounded-lg shadow-sm">
                <p className="text-gray-600 text-sm mb-1">Mean Absolute % Error (MAPE)</p>
                <p className="text-3xl font-bold text-blue-600">
                  {accuracyMetrics.mape.toFixed(1)}%
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  Lower is better - industry standard metric
                </p>
              </div>
              <div className="bg-white p-4 rounded-lg shadow-sm">
                <p className="text-gray-600 text-sm mb-1">Validated Campaigns</p>
                <p className="text-3xl font-bold text-purple-600">
                  {accuracyMetrics.predictedCount}/{accuracyMetrics.totalCount}
                </p>
                <p className="text-xs text-gray-500 mt-1">
                  Campaigns with prediction vs actual comparison
                </p>
              </div>
            </div>
            <div className="mt-3 p-3 bg-white/50 rounded border border-green-200">
              <p className="text-sm text-gray-700">
                <strong>Interpretation:</strong> This ML model achieved{' '}
                <strong className="text-green-700">{accuracyMetrics.accuracy.toFixed(1)}% accuracy</strong> in
                predicting campaign ROI for the current week compared to actual realized performance. 
                {accuracyMetrics.accuracy >= 85 && ' ✅ High confidence predictions.'}
                {accuracyMetrics.accuracy >= 70 && accuracyMetrics.accuracy < 85 && ' ⚠️ Moderate confidence - consider additional validation.'}
                {accuracyMetrics.accuracy < 70 && ' ⚠️ Lower confidence - external factors may be affecting performance.'}
              </p>
            </div>
          </div>
        )}

        {/* Model Summary */}
        <div className="p-4 bg-gray-50 rounded-lg border border-gray-200">
          <h3 className="text-gray-900 mb-2">Model Summary (Based on Past Performance)</h3>
          <ul className="space-y-1 text-gray-700">
            <li>
              • {predictions.filter((p) => p.recommendedChange > 0).length} campaigns recommended for increase
            </li>
            <li>
              • {predictions.filter((p) => p.recommendedChange < 0).length} campaigns recommended for decrease
            </li>
            <li>
              • Average Elasticity:{' '}
              {(
                predictions.reduce((sum, p) => sum + p.elasticity, 0) /
                predictions.length
              ).toFixed(2)}
            </li>
            <li>
              • Average Confidence:{' '}
              {(
                (predictions.reduce((sum, p) => sum + p.confidence, 0) /
                  predictions.length) *
                100
              ).toFixed(0)}
              %
            </li>
          </ul>
        </div>

        {/* Model Info */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 p-4 bg-blue-50 rounded-lg border border-blue-100">
          <div>
            <p className="text-blue-900 mb-1">Model Type</p>
            <p className="text-blue-600">Linear Regression</p>
          </div>
          <div>
            <p className="text-blue-900 mb-1">Training Window</p>
            <p className="text-blue-600">2 Weeks (14 days)</p>
          </div>
          <div>
            <p className="text-blue-900 mb-1">Elasticity Correction</p>
            <p className="text-blue-600">Enabled ✓</p>
          </div>
        </div>

        {/* ROI/ROAS Chart */}
        {detailed && (
          <div>
            <h3 className="text-gray-900 mb-4">ROI/ROAS Prediction Comparison</h3>
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis />
                <Tooltip />
                <Legend />
                <Bar dataKey="Current ROI" fill="#94a3b8" />
                <Bar dataKey="Expected ROI" fill="#3b82f6" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Elasticity Chart */}
        {detailed && (
          <div>
            <h3 className="text-gray-900 mb-4">Elasticity Analysis</h3>
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                <YAxis />
                <Tooltip />
                <Legend />
                <Line
                  type="monotone"
                  dataKey="elasticity"
                  stroke="#8b5cf6"
                  strokeWidth={2}
                  name="Elasticity"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        )}

        {/* Predictions Table */}
        <div>
          <h3 className="text-gray-900 mb-4">Prediction Metrics by Campaign</h3>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-4 py-3 text-left text-gray-900">Campaign</th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Current ROI"
                      sortKey="roi"
                      active={sortConfig.key === 'roi'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Expected ROI"
                      sortKey="expectedROI"
                      active={sortConfig.key === 'expectedROI'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Elasticity"
                      sortKey="elasticity"
                      active={sortConfig.key === 'elasticity'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Marginal Revenue"
                      sortKey="marginalRevenue"
                      active={sortConfig.key === 'marginalRevenue'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Recommended %"
                      sortKey="recommendedChange"
                      active={sortConfig.key === 'recommendedChange'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">Confidence</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {pagedRows.map((pred) => (
                  <tr key={pred.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-900">{pred.campaign}</td>
                    <td className="px-4 py-3 text-right text-gray-600">
                      {pred.roi.toFixed(2)}x
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`${
                          pred.expectedROI > pred.roi
                            ? 'text-green-600'
                            : pred.expectedROI < pred.roi
                            ? 'text-red-600'
                            : 'text-gray-900'
                        }`}
                      >
                        {pred.expectedROI.toFixed(2)}x
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex items-center justify-end gap-1">
                        {pred.elasticity > 1.0 ? (
                          <TrendingUp className="w-4 h-4 text-green-600" />
                        ) : pred.elasticity < 0.8 ? (
                          <TrendingDown className="w-4 h-4 text-red-600" />
                        ) : (
                          <Minus className="w-4 h-4 text-gray-400" />
                        )}
                        <span className="text-gray-900">
                          {pred.elasticity.toFixed(2)}
                        </span>
                      </div>
                    </td>
                    <td className="px-4 py-3 text-right text-gray-900">
                      ${pred.marginalRevenue.toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`inline-flex px-2 py-1 rounded ${
                          pred.recommendedChange > 0
                            ? 'bg-green-50 text-green-700'
                            : pred.recommendedChange < 0
                            ? 'bg-red-50 text-red-700'
                            : 'bg-gray-50 text-gray-700'
                        }`}
                      >
                        {pred.recommendedChange > 0 ? '+' : ''}
                        {pred.recommendedChange}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <div className="flex items-center justify-end gap-2">
                        <div className="w-16 h-2 bg-gray-200 rounded-full overflow-hidden">
                          <div
                            className={`h-full ${
                              pred.confidence >= 0.8
                                ? 'bg-green-500'
                                : pred.confidence >= 0.6
                                ? 'bg-yellow-500'
                                : 'bg-red-500'
                            }`}
                            style={{ width: `${pred.confidence * 100}%` }}
                          />
                        </div>
                        <span className="text-gray-600 w-12">
                          {(pred.confidence * 100).toFixed(0)}%
                        </span>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationControls currentPage={page} totalPages={totalPages} onPageChange={setPage} />
        </div>
      </div>
    </div>
  );
}

// Helper functions
function calculateElasticity(row: CampaignData): number {
  // Simplified elasticity calculation based on ROI and spend efficiency
  const efficiency = row.conversionValue / row.spend;
  const baseElasticity = 1.0;

  if (efficiency > 5) return baseElasticity + 0.3;
  if (efficiency > 3) return baseElasticity + 0.1;
  if (efficiency < 1.5) return baseElasticity - 0.3;

  return baseElasticity;
}

function calculateMarginalRevenue(row: CampaignData): number {
  // Marginal revenue per additional dollar spent
  const elasticity = calculateElasticity(row);
  const currentRevenue = row.conversionValue / row.spend;
  return Math.round(currentRevenue * elasticity * 100) / 100;
}

function calculateConfidence(row: CampaignData): number {
  // Confidence based on data consistency (simplified)
  let confidence = 0.7;

  // High ROI increases confidence
  if (row.roi > 3) confidence += 0.15;
  else if (row.roi < 1) confidence -= 0.15;

  // High spend (more data) increases confidence
  if (row.spend > 15000) confidence += 0.1;
  else if (row.spend < 5000) confidence -= 0.1;

  return Math.max(0.3, Math.min(0.95, confidence));
}
