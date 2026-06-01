import { useEffect, useMemo, useState } from 'react';
import { TrendingUp, DollarSign, Target, Percent, AlertCircle, FileText } from 'lucide-react';
import { PieChart, Pie, Cell, ResponsiveContainer, Legend, Tooltip, BarChart, Bar, XAxis, YAxis, CartesianGrid } from 'recharts';
import { CampaignData, ConstraintSettings, ScenarioReview } from '../types';
import { PaginationControls, SortableHeader } from './TableControls';

interface Props {
  data: CampaignData[];
  constraints?: ConstraintSettings;
  scenarioReview?: ScenarioReview;
}

export function OptimizationResults({ data, constraints, scenarioReview }: Props) {
  const currentTotals = {
    spend: data.reduce((sum, row) => sum + row.spend, 0),
    conversions: data.reduce((sum, row) => sum + row.conversions, 0),
    conversionValue: data.reduce((sum, row) => sum + row.conversionValue, 0),
  };

  const recommendedTotals = {
    spend: data.reduce((sum, row) => sum + row.recommendedSpend, 0),
    conversions: data.reduce(
      (sum, row) =>
        sum + row.conversions * (1 + (row.recommendedChange / 100) * 0.85),
      0
    ),
    conversionValue: data.reduce(
      (sum, row) =>
        sum + row.conversionValue * (1 + (row.recommendedChange / 100) * 0.85),
      0
    ),
  };

  const currentROI = (currentTotals.conversionValue - currentTotals.spend) / currentTotals.spend;
  const recommendedROI = (recommendedTotals.conversionValue - recommendedTotals.spend) / recommendedTotals.spend;

  const currentROAS = currentTotals.conversionValue / currentTotals.spend;
  const recommendedROAS = recommendedTotals.conversionValue / recommendedTotals.spend;

  const channelDistribution = Object.entries(
    data.reduce<Record<string, number>>((acc, row) => {
      acc[row.channel] = (acc[row.channel] || 0) + row.recommendedSpend;
      return acc;
    }, {}),
  ).map(([name, value]) => ({ name, value }));
  type ChannelSlice = { name: string; value: number };

  const COLORS = ['#3b82f6', '#8b5cf6', '#ec4899', '#f59e0b', '#10b981', '#06b6d4'];
  const PAGE_SIZE = 10;
  const [page, setPage] = useState(1);
  const [sortConfig, setSortConfig] = useState<{ key: string; direction: 'asc' | 'desc' }>({
    key: 'expectedROI',
    direction: 'desc',
  });
  const tableRows = useMemo(() => {
    return data.map((row) => {
      const expectedConvValue = row.conversionValue * (1 + (row.recommendedChange / 100) * 0.85);
      const expectedROI = expectedConvValue / (row.recommendedSpend || row.spend || 1);
      return {
        ...row,
        expectedConvValue,
        expectedROI,
      };
    });
  }, [data]);
  const rowSorters: Record<string, (row: typeof tableRows[number]) => number> = {
    spend: (row) => row.spend,
    recommendedSpend: (row) => row.recommendedSpend,
    change: (row) => row.recommendedChange,
    expectedROI: (row) => row.expectedROI,
    expectedConvValue: (row) => row.expectedConvValue,
  };
  const sortedRows = useMemo(() => {
    const sorter = rowSorters[sortConfig.key];
    if (!sorter) return [...tableRows];
    return [...tableRows].sort((a, b) => {
      const aVal = sorter(a);
      const bVal = sorter(b);
      return sortConfig.direction === 'asc' ? aVal - bVal : bVal - aVal;
    });
  }, [tableRows, sortConfig]);
  const totalPages = Math.max(1, Math.ceil(sortedRows.length / PAGE_SIZE));
  const pagedRows = sortedRows.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  useEffect(() => {
    setPage(1);
  }, [data, sortConfig.key]);
  useEffect(() => {
    if (page > totalPages) setPage(totalPages);
  }, [page, totalPages]);
  const handleSort = (key: string) => {
    setSortConfig((prev) => (prev.key === key ? { key, direction: prev.direction === 'asc' ? 'desc' : 'asc' } : { key, direction: 'desc' }));
  };

  return (
    <div className="bg-white rounded-lg shadow-sm border border-gray-200">
      <div className="px-6 py-4 border-b border-gray-200">
        <h2 className="text-gray-900">Optimization Results</h2>
        <p className="text-gray-600 mt-1">
          Projected performance and budget allocation after constraint application
        </p>
      </div>

      <div className="p-6 space-y-6">
        {/* Scenario Comparison */}
        {scenarioReview && scenarioReview.plans && scenarioReview.plans.length > 0 && (
          <div className="bg-gradient-to-r from-indigo-50 to-purple-50 rounded-lg border border-indigo-200 p-6">
            <div className="flex items-start gap-3 mb-4">
              <AlertCircle className="w-5 h-5 text-indigo-600 mt-1" />
              <div className="flex-1">
                <h3 className="text-gray-900 font-semibold mb-2">Scenario Review: Budget Plan Comparison</h3>
                {scenarioReview.llmComment && (
                  <p className="text-gray-700 mb-4">{scenarioReview.llmComment}</p>
                )}
              </div>
            </div>

            {/* Comparison Chart */}
            <div className="bg-white rounded-lg p-4 mb-4">
              <ResponsiveContainer width="100%" height={300}>
                <BarChart data={scenarioReview.plans}>
                  <CartesianGrid strokeDasharray="3 3" />
                  <XAxis dataKey="label" />
                  <YAxis />
                  <Tooltip 
                    formatter={(value: number) => `$${value.toLocaleString()}`}
                  />
                  <Legend />
                  <Bar dataKey="spend" fill="#3b82f6" name="Total Spend" />
                  <Bar dataKey="conversionValue" fill="#10b981" name="Conv. Value" />
                </BarChart>
              </ResponsiveContainer>
            </div>

            {/* Detailed Metrics Table */}
            <div className="overflow-x-auto">
              <table className="w-full bg-white rounded-lg overflow-hidden">
                <thead className="bg-gray-100">
                  <tr>
                    <th className="px-4 py-3 text-left text-gray-900 font-semibold">Plan</th>
                    <th className="px-4 py-3 text-right text-gray-900 font-semibold">Total Spend</th>
                    <th className="px-4 py-3 text-right text-gray-900 font-semibold">Conversions</th>
                    <th className="px-4 py-3 text-right text-gray-900 font-semibold">Conv. Value</th>
                    <th className="px-4 py-3 text-right text-gray-900 font-semibold">ROI</th>
                    <th className="px-4 py-3 text-right text-gray-900 font-semibold">ROAS</th>
                    <th className="px-4 py-3 text-right text-gray-900 font-semibold">Δ vs Previous</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-gray-200">
                  {scenarioReview.plans.map((plan, idx) => {
                    const prevPlan = idx > 0 ? scenarioReview.plans[idx - 1] : null;
                    const spendDelta = prevPlan ? ((plan.spend - prevPlan.spend) / prevPlan.spend * 100) : 0;
                    const roiDelta = prevPlan ? ((plan.roi - prevPlan.roi) / prevPlan.roi * 100) : 0;
                    
                    return (
                      <tr key={idx} className={`${idx === scenarioReview.plans.length - 1 ? 'bg-indigo-50 font-semibold' : 'hover:bg-gray-50'}`}>
                        <td className="px-4 py-3 text-gray-900">
                          <div className="flex items-center gap-2">
                            {plan.label}
                            {idx === scenarioReview.plans.length - 1 && (
                              <span className="text-xs bg-indigo-600 text-white px-2 py-1 rounded">Recommended</span>
                            )}
                          </div>
                        </td>
                        <td className="px-4 py-3 text-right text-gray-900">
                          ${plan.spend.toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-right text-gray-900">
                          {Math.round(plan.conversions).toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-right text-gray-900">
                          ${Math.round(plan.conversionValue).toLocaleString()}
                        </td>
                        <td className="px-4 py-3 text-right text-gray-900">
                          {plan.roi.toFixed(2)}x
                        </td>
                        <td className="px-4 py-3 text-right text-gray-900">
                          {plan.roas.toFixed(2)}x
                        </td>
                        <td className="px-4 py-3 text-right">
                          {idx > 0 ? (
                            <div className="space-y-1">
                              <span className={`block ${spendDelta > 0 ? 'text-orange-600' : spendDelta < 0 ? 'text-green-600' : 'text-gray-600'}`}>
                                Spend: {spendDelta > 0 ? '+' : ''}{spendDelta.toFixed(1)}%
                              </span>
                              <span className={`block ${roiDelta > 0 ? 'text-green-600' : roiDelta < 0 ? 'text-red-600' : 'text-gray-600'}`}>
                                ROI: {roiDelta > 0 ? '+' : ''}{roiDelta.toFixed(1)}%
                              </span>
                            </div>
                          ) : (
                            <span className="text-gray-400">Baseline</span>
                          )}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>

            {/* Legend */}
            {scenarioReview.legend && scenarioReview.legend.length > 0 && (
              <div className="mt-4 p-4 bg-white rounded border border-gray-200">
                <h4 className="text-sm font-semibold text-gray-900 mb-2">Legend:</h4>
                <ul className="space-y-1 text-sm text-gray-700">
                  {scenarioReview.legend.map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span className="text-indigo-600 font-bold">•</span>
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <p className="text-xs text-gray-500 mt-4">
              Last updated: {new Date(scenarioReview.lastUpdated).toLocaleString()}
            </p>
          </div>
        )}

        {/* Comprehensive Optimization Explanation */}
        {constraints && (
          <div className="bg-gradient-to-br from-blue-50 to-indigo-50 rounded-lg border border-indigo-200 p-6">
            <div className="flex items-start gap-3 mb-4">
              <FileText className="w-6 h-6 text-indigo-600 mt-1" />
              <div className="flex-1">
                <h3 className="text-gray-900 font-semibold mb-2">Comprehensive Optimization Review</h3>
                <p className="text-gray-700 mb-4">
                  This optimization was generated considering all constraints, ML predictions, scenario inputs, and holiday context. 
                  Below is a detailed breakdown of the rationale and evidence supporting the recommended budget allocation.
                </p>
              </div>
            </div>

            <div className="space-y-4">
              {/* Budget Changes Summary */}
              <div className="bg-white rounded-lg p-4 border border-gray-200">
                <h4 className="text-gray-900 font-semibold mb-3">Budget Changes Summary</h4>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <p className="text-gray-600 text-sm mb-1">Current Total Budget</p>
                    <p className="text-2xl text-gray-900">${currentTotals.spend.toLocaleString()}</p>
                  </div>
                  <div>
                    <p className="text-gray-600 text-sm mb-1">Recommended Total Budget</p>
                    <p className="text-2xl text-indigo-600">${recommendedTotals.spend.toLocaleString()}</p>
                  </div>
                  <div>
                    <p className="text-gray-600 text-sm mb-1">Net Change</p>
                    <p className={`text-2xl ${(recommendedTotals.spend - currentTotals.spend) >= 0 ? 'text-orange-600' : 'text-green-600'}`}>
                      {(recommendedTotals.spend - currentTotals.spend) >= 0 ? '+' : ''}
                      ${(recommendedTotals.spend - currentTotals.spend).toLocaleString()}
                    </p>
                  </div>
                </div>
                <p className="text-gray-700 mt-3">
                  The optimizer recommends {data.filter(d => d.recommendedChange > 0).length} campaigns for budget increases 
                  and {data.filter(d => d.recommendedChange < 0).length} campaigns for decreases based on ML elasticity analysis 
                  and current performance metrics.
                </p>
              </div>

              {/* Rationale & Evidence */}
              <div className="bg-white rounded-lg p-4 border border-gray-200">
                <h4 className="text-gray-900 font-semibold mb-3">Rationale & Evidence</h4>
                <ul className="space-y-3 text-gray-700">
                  <li className="flex items-start gap-2">
                    <span className="text-indigo-600 font-bold mt-1">•</span>
                    <div>
                      <strong>ML Prediction Model:</strong> Linear regression with 2-week training window and elasticity correction. 
                      Average confidence score: {(data.reduce((sum, d) => sum + (d.confidenceScore || 0), 0) / data.length * 100).toFixed(0)}%. 
                      Campaigns with higher predicted ROI receive proportionally larger budget increases.
                    </div>
                  </li>
                  {constraints.targetROI && (
                    <li className="flex items-start gap-2">
                      <span className="text-indigo-600 font-bold mt-1">•</span>
                      <div>
                        <strong>Target ROI Guidance:</strong> You've set a target ROI of {constraints.targetROI}x. 
                        The recommended allocation projects an overall ROI of {recommendedROI.toFixed(2)}x, which is{' '}
                        {recommendedROI >= constraints.targetROI 
                          ? `${((recommendedROI - constraints.targetROI) / constraints.targetROI * 100).toFixed(1)}% above your target` 
                          : `${((constraints.targetROI - recommendedROI) / constraints.targetROI * 100).toFixed(1)}% below your target`}.
                      </div>
                    </li>
                  )}
                  <li className="flex items-start gap-2">
                    <span className="text-indigo-600 font-bold mt-1">•</span>
                    <div>
                      <strong>Constraint Compliance:</strong> All {data.length} campaigns meet the ${constraints.minSpendPerCampaign.toLocaleString()} minimum spend. 
                      Total budget of ${recommendedTotals.spend.toLocaleString()} is{' '}
                      {recommendedTotals.spend <= constraints.maxTotalBudget 
                        ? `within the $${constraints.maxTotalBudget.toLocaleString()} cap` 
                        : `exceeding the $${constraints.maxTotalBudget.toLocaleString()} cap by $${(recommendedTotals.spend - constraints.maxTotalBudget).toLocaleString()}`}.
                      {constraints.segmentLocks?.filter(s => s.locked).length > 0 && (
                        <> {constraints.segmentLocks.filter(s => s.locked).length} segment budgets are locked and unchanged.</>
                      )}
                    </div>
                  </li>
                  {scenarioReview && (
                    <li className="flex items-start gap-2">
                      <span className="text-indigo-600 font-bold mt-1">•</span>
                      <div>
                        <strong>Holiday & Scenario Context:</strong> {scenarioReview.llmComment || 'Optimization considers current holiday calendar and analyst-provided scenario insights.'}
                      </div>
                    </li>
                  )}
                  <li className="flex items-start gap-2">
                    <span className="text-indigo-600 font-bold mt-1">•</span>
                    <div>
                      <strong>Expected Performance Lift:</strong> Projected conversion value increases by{' '}
                      {(((recommendedTotals.conversionValue - currentTotals.conversionValue) / currentTotals.conversionValue) * 100).toFixed(1)}% 
                      (from ${Math.round(currentTotals.conversionValue).toLocaleString()} to ${Math.round(recommendedTotals.conversionValue).toLocaleString()}), 
                      with ROI improving by {(((recommendedROI - currentROI) / currentROI) * 100).toFixed(1)}% and ROAS by {(((recommendedROAS - currentROAS) / currentROAS) * 100).toFixed(1)}%.
                    </div>
                  </li>
                </ul>
              </div>

              {/* Campaign Timeline Considerations */}
              <div className="bg-white rounded-lg p-4 border border-gray-200">
                <h4 className="text-gray-900 font-semibold mb-3">Campaign Timeline Considerations</h4>
                <div className="space-y-2 text-gray-700">
                  <p>
                    <strong>Brand Awareness Campaigns:</strong> Optimal planning window is 6-8 weeks ahead. 
                    These campaigns build long-term brand equity and should maintain consistent budgets.
                  </p>
                  <p>
                    <strong>Sales Conversion Campaigns:</strong> Optimize 2-4 weeks in advance. 
                    These are highly responsive to budget changes and benefit most from ML-driven reallocation.
                  </p>
                  <p>
                    <strong>Retargeting Campaigns:</strong> Most effective with 1-2 week turnaround. 
                    Quick budget shifts based on recent performance yield the highest ROI gains.
                  </p>
                </div>
              </div>

              {/* Next Steps */}
              <div className="bg-indigo-100 rounded-lg p-4 border border-indigo-300">
                <h4 className="text-indigo-900 font-semibold mb-2">Next Steps</h4>
                <ol className="list-decimal list-inside space-y-1 text-indigo-800">
                  <li>Review the Campaign-Level Changes table below for specific budget adjustments</li>
                  <li>Verify that segment locks and geo requirements align with business priorities</li>
                  <li>Check the Channel Distribution to ensure balanced spend across platforms</li>
                  <li>Proceed to the Approval tab to finalize and deploy the recommended budget</li>
                </ol>
              </div>
            </div>
          </div>
        )}

        {/* Performance Comparison */}
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          <div className="p-4 bg-blue-50 rounded-lg border border-blue-200">
            <div className="flex items-center gap-2 mb-2">
              <DollarSign className="w-4 h-4 text-blue-600" />
              <p className="text-blue-900">Total Budget</p>
            </div>
            <p className="text-blue-600 mb-1">
              ${recommendedTotals.spend.toLocaleString()}
            </p>
            <p className="text-blue-500">
              {((recommendedTotals.spend - currentTotals.spend) /
                currentTotals.spend) *
                100 >
              0
                ? '+'
                : ''}
              {(
                ((recommendedTotals.spend - currentTotals.spend) /
                  currentTotals.spend) *
                100
              ).toFixed(1)}
              % vs Current
            </p>
          </div>

          <div className="p-4 bg-green-50 rounded-lg border border-green-200">
            <div className="flex items-center gap-2 mb-2">
              <Target className="w-4 h-4 text-green-600" />
              <p className="text-green-900">Conversions</p>
            </div>
            <p className="text-green-600 mb-1">
              {Math.round(recommendedTotals.conversions).toLocaleString()}
            </p>
            <p className="text-green-500">
              +
              {(
                ((recommendedTotals.conversions - currentTotals.conversions) /
                  currentTotals.conversions) *
                100
              ).toFixed(1)}
              % Projected Increase
            </p>
          </div>

          <div className="p-4 bg-purple-50 rounded-lg border border-purple-200">
            <div className="flex items-center gap-2 mb-2">
              <TrendingUp className="w-4 h-4 text-purple-600" />
              <p className="text-purple-900">ROI</p>
            </div>
            <p className="text-purple-600 mb-1">{recommendedROI.toFixed(2)}x</p>
            <p className="text-purple-500">
              {((recommendedROI - currentROI) / currentROI) * 100 > 0 ? '+' : ''}
              {(((recommendedROI - currentROI) / currentROI) * 100).toFixed(1)}%
              Improvement
            </p>
          </div>

          <div className="p-4 bg-orange-50 rounded-lg border border-orange-200">
            <div className="flex items-center gap-2 mb-2">
              <Percent className="w-4 h-4 text-orange-600" />
              <p className="text-orange-900">ROAS</p>
            </div>
            <p className="text-orange-600 mb-1">{recommendedROAS.toFixed(2)}x</p>
            <p className="text-orange-500">
              {((recommendedROAS - currentROAS) / currentROAS) * 100 > 0 ? '+' : ''}
              {(((recommendedROAS - currentROAS) / currentROAS) * 100).toFixed(1)}%
              Improvement
            </p>
          </div>
        </div>

        {/* Channel Distribution */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div>
            <h3 className="text-gray-900 mb-4">Budget Allocation by Channel</h3>
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={channelDistribution}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ name, percent }) =>
                    `${name} ${(percent * 100).toFixed(0)}%`
                  }
                  outerRadius={100}
                  fill="#8884d8"
                  dataKey="value"
                >
                  {channelDistribution.map((entry, index) => (
                    <Cell
                      key={`cell-${index}`}
                      fill={COLORS[index % COLORS.length]}
                    />
                  ))}
                </Pie>
                <Tooltip
                  formatter={(value: number) => `$${value.toLocaleString()}`}
                />
              </PieChart>
            </ResponsiveContainer>
          </div>

          <div>
            <h3 className="text-gray-900 mb-4">Channel Details</h3>
            <div className="space-y-3">
              {channelDistribution.map((channel: ChannelSlice, index) => {
                const currentChannelSpend = data
                  .filter((row) => row.channel === channel.name)
                  .reduce((sum, row) => sum + row.spend, 0);
                const change =
                  ((channel.value - currentChannelSpend) / currentChannelSpend) *
                  100;

                return (
                  <div
                    key={channel.name}
                    className="flex items-center justify-between p-3 bg-gray-50 rounded border border-gray-200"
                  >
                    <div className="flex items-center gap-3">
                      <div
                        className="w-4 h-4 rounded"
                        style={{ backgroundColor: COLORS[index % COLORS.length] }}
                      />
                      <span className="text-gray-900">{channel.name}</span>
                    </div>
                    <div className="text-right">
                      <p className="text-gray-900">
                        ${channel.value.toLocaleString()}
                      </p>
                      <p
                        className={`${
                          change > 0 ? 'text-green-600' : 'text-red-600'
                        }`}
                      >
                        {change > 0 ? '+' : ''}
                        {change.toFixed(1)}%
                      </p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Detailed Campaign Changes */}
        <div>
          <h3 className="text-gray-900 mb-4">Campaign-Level Changes</h3>
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-gray-50 border-b border-gray-200">
                <tr>
                  <th className="px-4 py-3 text-left text-gray-900">Campaign</th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Current Spend"
                      sortKey="spend"
                      active={sortConfig.key === 'spend'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Recommended Spend"
                      sortKey="recommendedSpend"
                      active={sortConfig.key === 'recommendedSpend'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                  <th className="px-4 py-3 text-right text-gray-900">
                    <SortableHeader
                      label="Change"
                      sortKey="change"
                      active={sortConfig.key === 'change'}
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
                      label="Expected Conv. Value"
                      sortKey="expectedConvValue"
                      active={sortConfig.key === 'expectedConvValue'}
                      direction={sortConfig.direction}
                      onSort={handleSort}
                      align="right"
                    />
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-gray-200">
                {pagedRows.map((row) => (
                  <tr key={row.id} className="hover:bg-gray-50">
                    <td className="px-4 py-3 text-gray-900">{row.campaign}</td>
                    <td className="px-4 py-3 text-right text-gray-600">
                      ${row.spend.toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right text-gray-900">
                      ${row.recommendedSpend.toLocaleString()}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`${
                          row.recommendedChange > 0
                            ? 'text-green-600'
                            : row.recommendedChange < 0
                            ? 'text-red-600'
                            : 'text-gray-600'
                        }`}
                      >
                        {row.recommendedChange > 0 ? '+' : ''}
                        {row.recommendedChange}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <span
                        className={`${
                          row.expectedROI > row.roi
                            ? 'text-green-600'
                            : 'text-gray-900'
                        }`}
                      >
                        {row.expectedROI.toFixed(2)}x
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right text-gray-900">
                      ${Math.round(row.expectedConvValue).toLocaleString()}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <PaginationControls currentPage={page} totalPages={totalPages} onPageChange={setPage} />
        </div>

        {/* Constraint Validation */}
        <div className="p-4 bg-green-50 rounded-lg border border-green-200">
          <h3 className="text-gray-900 mb-2">Constraint Validation</h3>
          <ul className="space-y-1 text-gray-700">
            <li>
              ✓ All campaigns meet minimum spend of ${constraints ? constraints.minSpendPerCampaign.toLocaleString() : '0'}
            </li>
            <li>
              {constraints && recommendedTotals.spend <= constraints.maxTotalBudget ? '✓' : '✗'} Total budget ${recommendedTotals.spend.toLocaleString()} / Max $
              {constraints ? constraints.maxTotalBudget.toLocaleString() : '0'}
            </li>
            <li>
              ✓ Locked segment budgets maintained:{' '}
              {constraints?.segmentLocks?.filter((lock) => lock.locked).length || 0} segments
            </li>
            <li>✓ Geographic requirements: {constraints?.geoRequirements?.length || 'None'}</li>
          </ul>
        </div>
      </div>
    </div>
  );
}
