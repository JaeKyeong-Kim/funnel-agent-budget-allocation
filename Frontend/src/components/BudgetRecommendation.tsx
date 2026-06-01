import { TrendingUp, DollarSign, Target, Zap, ArrowRight, Sparkles } from 'lucide-react';
import { CampaignData } from '../types';

interface Props {
  data: CampaignData[];
}

export function BudgetRecommendation({ data }: Props) {
  // Calculate top 5 campaigns with biggest recommended changes
  const topChanges = [...data]
    .filter(c => Math.abs(c.recommendedChange) > 5)
    .sort((a, b) => Math.abs(b.recommendedChange) - Math.abs(a.recommendedChange))
    .slice(0, 5);

  const currentTotals = {
    spend: data.reduce((sum, row) => sum + row.spend, 0),
    conversionValue: data.reduce((sum, row) => sum + row.conversionValue, 0),
  };

  const recommendedTotals = {
    spend: data.reduce((sum, row) => sum + row.recommendedSpend, 0),
    conversionValue: data.reduce(
      (sum, row) => sum + row.conversionValue * (1 + (row.recommendedChange / 100) * 0.85),
      0
    ),
  };

  const currentROI = (currentTotals.conversionValue - currentTotals.spend) / currentTotals.spend;
  const recommendedROI = (recommendedTotals.conversionValue - recommendedTotals.spend) / recommendedTotals.spend;
  const roiGain = ((recommendedROI - currentROI) / currentROI) * 100;
  const spendChange = recommendedTotals.spend - currentTotals.spend;
  const revenueGain = recommendedTotals.conversionValue - currentTotals.conversionValue;

  return (
    <div className="space-y-6">
      {/* Hero Section - Next Week Budget Recommendation */}
      <div className="bg-gradient-to-br from-blue-600 via-indigo-600 to-purple-600 rounded-2xl shadow-2xl p-8 text-white">
        <div className="flex items-center gap-3 mb-4">
          <Sparkles className="w-8 h-8" />
          <h2 className="text-3xl font-bold">Next Week Budget Recommendation</h2>
        </div>
        <p className="text-blue-100 text-lg mb-8">
          AI-optimized budget allocation for maximum ROI based on historical performance, market trends, and seasonal factors
        </p>

        {/* Key Metrics Grid */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 mb-8">
          <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
            <div className="flex items-center gap-2 mb-2">
              <DollarSign className="w-5 h-5 text-emerald-300" />
              <span className="text-sm text-blue-100">Total Budget</span>
            </div>
            <div className="text-3xl font-bold mb-2">
              ${recommendedTotals.spend.toLocaleString(undefined, { maximumFractionDigits: 0 })}
            </div>
            <div className={`flex items-center gap-1 text-sm ${spendChange >= 0 ? 'text-amber-300' : 'text-emerald-300'}`}>
              <ArrowRight className="w-4 h-4" />
              {spendChange >= 0 ? '+' : ''}{spendChange.toLocaleString(undefined, { maximumFractionDigits: 0 })} vs current
            </div>
          </div>

          <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
            <div className="flex items-center gap-2 mb-2">
              <TrendingUp className="w-5 h-5 text-emerald-300" />
              <span className="text-sm text-blue-100">Expected ROI</span>
            </div>
            <div className="text-3xl font-bold mb-2">
              {recommendedROI.toFixed(2)}x
            </div>
            <div className="flex items-center gap-1 text-sm text-emerald-300">
              <Zap className="w-4 h-4" />
              +{roiGain.toFixed(1)}% improvement
            </div>
          </div>

          <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
            <div className="flex items-center gap-2 mb-2">
              <Target className="w-5 h-5 text-emerald-300" />
              <span className="text-sm text-blue-100">Revenue Gain</span>
            </div>
            <div className="text-3xl font-bold mb-2">
              ${revenueGain.toLocaleString(undefined, { maximumFractionDigits: 0 })}
            </div>
            <div className="text-sm text-emerald-300">
              Additional revenue expected
            </div>
          </div>
        </div>

        {/* Quick Summary */}
        <div className="bg-white/10 backdrop-blur-sm rounded-xl p-6 border border-white/20">
          <h3 className="text-lg font-semibold mb-3">💡 What This Means</h3>
          <ul className="space-y-2 text-blue-50">
            <li className="flex items-start gap-2">
              <span className="text-emerald-300 mt-1">•</span>
              <span>
                {spendChange >= 0 ? 'Increase' : 'Decrease'} total budget by <strong>${Math.abs(spendChange).toLocaleString(undefined, { maximumFractionDigits: 0 })}</strong> for optimal performance
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-emerald-300 mt-1">•</span>
              <span>
                Expected to generate <strong>${revenueGain.toLocaleString(undefined, { maximumFractionDigits: 0 })}</strong> more revenue
              </span>
            </li>
            <li className="flex items-start gap-2">
              <span className="text-emerald-300 mt-1">•</span>
              <span>
                ROI improvement of <strong>{roiGain.toFixed(1)}%</strong> through strategic reallocation
              </span>
            </li>
          </ul>
        </div>
      </div>

      {/* Top 5 Recommended Changes */}
      <div className="bg-white rounded-xl shadow-sm border border-gray-200 p-6">
        <h3 className="text-xl font-bold text-gray-900 mb-4 flex items-center gap-2">
          <Zap className="w-5 h-5 text-amber-500" />
          Top 5 Budget Adjustments
        </h3>
        <p className="text-gray-600 mb-6">
          Focus on these campaigns for maximum impact next week
        </p>
        
        <div className="space-y-4">
          {topChanges.map((campaign, idx) => {
            const changeAmount = campaign.recommendedSpend - campaign.spend;
            const isIncrease = changeAmount > 0;
            
            return (
              <div key={campaign.id} className="flex items-center gap-4 p-4 rounded-lg border border-gray-200 hover:border-indigo-300 transition-colors">
                <div className="flex-shrink-0 w-8 h-8 rounded-full bg-indigo-100 text-indigo-700 font-bold flex items-center justify-center">
                  {idx + 1}
                </div>
                
                <div className="flex-1 min-w-0">
                  <div className="font-semibold text-gray-900 truncate">{campaign.campaign}</div>
                  <div className="text-sm text-gray-600">
                    {campaign.segment} • {campaign.channel} • {campaign.region}
                  </div>
                </div>

                <div className="flex items-center gap-4">
                  <div className="text-right">
                    <div className="text-sm text-gray-600">Current</div>
                    <div className="font-semibold text-gray-900">${campaign.spend.toLocaleString()}</div>
                  </div>
                  
                  <ArrowRight className={`w-5 h-5 ${isIncrease ? 'text-green-500' : 'text-orange-500'}`} />
                  
                  <div className="text-right">
                    <div className="text-sm text-gray-600">Recommended</div>
                    <div className="font-semibold text-indigo-600">${campaign.recommendedSpend.toLocaleString()}</div>
                  </div>
                  
                  <div className={`px-3 py-1 rounded-full text-sm font-semibold ${
                    isIncrease 
                      ? 'bg-green-100 text-green-700' 
                      : 'bg-orange-100 text-orange-700'
                  }`}>
                    {isIncrease ? '+' : ''}{campaign.recommendedChange}%
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
