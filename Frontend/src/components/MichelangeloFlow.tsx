import { useEffect, useState } from 'react';
import { Check, AlertCircle, Database, Brain, MessageSquare, Target, UserCheck, Loader2 } from 'lucide-react';

interface FlowStatus {
  dataIngestion: 'pending' | 'in-progress' | 'complete' | 'error';
  mlPrediction: 'pending' | 'in-progress' | 'complete' | 'error';
  llmExplanation: 'pending' | 'in-progress' | 'complete' | 'error';
  constraintApplication: 'pending' | 'in-progress' | 'complete' | 'error';
  optimization: 'pending' | 'in-progress' | 'complete' | 'error';
  humanApproval: 'pending' | 'in-progress' | 'complete' | 'error';
}

const FLOW_STEP_ORDER: Array<keyof FlowStatus> = [
  'dataIngestion',
  'mlPrediction',
  'llmExplanation',
  'constraintApplication',
  'optimization',
  'humanApproval',
];

interface Props {
  status: FlowStatus;
  currentWeek?: string;
  optimizationCount?: number;
}

export function MichelangeloFlow({ status, currentWeek, optimizationCount = 0 }: Props) {
  const [animatedStatuses, setAnimatedStatuses] = useState<FlowStatus>(() => ({
    ...status,
    dataIngestion: 'pending',
    mlPrediction: 'pending',
    llmExplanation: 'pending',
    constraintApplication: 'pending',
    optimization: 'pending',
    humanApproval: 'pending',
  }));
  const [animatedProgress, setAnimatedProgress] = useState(0);
  useEffect(() => {
    const timeouts: Array<ReturnType<typeof setTimeout>> = [];
    FLOW_STEP_ORDER.forEach((step, index) => {
      const delay = index * 700;
      timeouts.push(
        setTimeout(() => {
          setAnimatedStatuses((prev) => ({ ...prev, [step]: 'in-progress' }));
        }, delay),
      );
      timeouts.push(
        setTimeout(() => {
          setAnimatedStatuses((prev) => ({ ...prev, [step]: status[step] }));
        }, delay + 700),
      );
    });
    return () => {
      timeouts.forEach(clearTimeout);
    };
  }, [status]);
  useEffect(() => {
    const targetProgress =
      (FLOW_STEP_ORDER.filter((step) => status[step] === 'complete').length / FLOW_STEP_ORDER.length) * 100;
    
    // Smoother progressive animation
    let currentProgress = animatedProgress;
    const increment = (targetProgress - currentProgress) / 20;
    const interval = setInterval(() => {
      currentProgress += increment;
      if (Math.abs(currentProgress - targetProgress) < 1) {
        setAnimatedProgress(targetProgress);
        clearInterval(interval);
      } else {
        setAnimatedProgress(currentProgress);
      }
    }, 50);
    
    return () => clearInterval(interval);
  }, [status]);

  const combinedOptimizationStatus =
    animatedStatuses.optimization === 'in-progress' || animatedStatuses.constraintApplication === 'in-progress'
      ? 'in-progress'
      : animatedStatuses.optimization === 'complete' && animatedStatuses.constraintApplication === 'complete'
      ? 'complete'
      : animatedStatuses.optimization === 'error' || animatedStatuses.constraintApplication === 'error'
      ? 'error'
      : 'pending';

  const steps = [
    {
      id: 'dataIngestion',
      label: 'Data Ingestion',
      description: 'Campaign Performance Data',
      icon: Database,
      status: animatedStatuses.dataIngestion,
    },
    {
      id: 'mlPrediction',
      label: 'AI Prediction',
      description: 'Liner Regression Model(ML)',
      icon: Brain,
      status: animatedStatuses.mlPrediction,
    },
    {
      id: 'llmExplanation',
      label: 'Marketing KPI Analysis and Explanation',
      description: 'EDMOND LLM',
      icon: MessageSquare,
      status: animatedStatuses.llmExplanation,
    },
    {
      id: 'optimization',
      label: 'AI Insight-Driven Budget Optimization',
      description: 'Constraint-Based Optimization',
      icon: Target,
      status: combinedOptimizationStatus,
    },
    {
      id: 'humanApproval',
      label: 'Approval',
      description: 'Director Approval',
      icon: UserCheck,
      status: animatedStatuses.humanApproval,
    },
  ];

  const getStepIcon = (stepStatus: string, StepIcon: any) => {
    if (stepStatus === 'error') {
      return <AlertCircle className="w-8 h-8 text-white" />;
    }
    return (
      <div className="relative flex items-center justify-center">
        <StepIcon
          className={`w-8 h-8 ${
            stepStatus === 'pending' ? 'text-gray-400' : 'text-white/70'
          } ${stepStatus === 'in-progress' ? 'animate-pulse' : ''}`}
        />
        {stepStatus === 'complete' && (
          <Check className="w-8 h-8 text-white absolute pointer-events-none opacity-60" />
        )}
      </div>
    );
  };

  const getStepColor = (stepStatus: string) => {
    switch (stepStatus) {
      case 'complete':
        return 'bg-gradient-to-br from-green-500 to-green-600';
      case 'in-progress':
        return 'bg-gradient-to-br from-blue-500 to-blue-600';
      case 'error':
        return 'bg-gradient-to-br from-red-500 to-red-600';
      default:
        return 'bg-gray-100';
    }
  };

  const getTextColor = (stepStatus: string) => {
    switch (stepStatus) {
      case 'complete':
        return 'text-green-700';
      case 'in-progress':
        return 'text-blue-700';
      case 'error':
        return 'text-red-700';
      default:
        return 'text-gray-500';
    }
  };

  const completedSteps = steps.filter(s => s.status === 'complete').length;
  const totalSteps = steps.length;
  const progressPercent = animatedProgress;

  return (
    <div className="bg-white rounded-xl shadow-lg border border-gray-200 p-8">
      <div className="mb-6">
        <div className="flex items-center justify-between mb-2">
          <div>
            <h2 className="text-gray-900 mb-1">AI Funnel Workflow</h2>
            <p className="text-gray-600">6-Stage Integrated Optimization Process</p>
          </div>
          <div className="flex items-center gap-3">
            {currentWeek && (
              <div className="px-4 py-2 bg-blue-50 text-blue-700 rounded-lg border border-blue-200">
                📅 {currentWeek}
              </div>
            )}
            {combinedOptimizationStatus === 'in-progress' && (
              <div className="px-4 py-2 bg-blue-50 text-blue-700 rounded-lg border border-blue-200 flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin" />
                Optimization iterations: {optimizationCount}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Flow Visualization */}
      <div className="relative mb-8">
        {/* Progress Line */}
        <div className="absolute top-12 left-0 right-0 h-1 bg-gray-200 rounded-full" 
          style={{ left: '60px', right: '60px' }} 
        />
        <div 
          className="absolute top-12 left-0 h-1 bg-gradient-to-r from-green-500 to-blue-500 rounded-full transition-all duration-1000"
          style={{ 
            left: '60px',
            width: `calc(${progressPercent}% - 120px)`,
          }} 
        />

        {/* Steps */}
        <div className="flex items-start justify-between relative">
          {steps.map((step, index) => {
            const isLast = index === steps.length - 1;

            return (
              <div key={step.id} className="flex flex-col items-center flex-1">
                {/* Step Icon */}
                <div
                  className={`w-24 h-24 rounded-2xl ${getStepColor(
                    step.status
                  )} flex items-center justify-center mb-4 shadow-xl transition-all duration-500 transform ${
                    step.status === 'in-progress' ? 'scale-110 shadow-2xl ring-4 ring-blue-200' : 'hover:scale-105'
                  }`}
                >
                  {getStepIcon(step.status, step.icon)}
                </div>

                {/* Step Label */}
                <div className="text-center">
                  <p className={`text-gray-900 mb-1`}>
                    {step.label}
                  </p>
                  <p className="text-gray-500 mb-2">{step.description}</p>
                  <div className={`inline-flex px-3 py-1 rounded-full ${
                    step.status === 'complete'
                      ? 'bg-green-100 text-green-700'
                      : step.status === 'in-progress'
                      ? 'bg-blue-100 text-blue-700'
                      : step.status === 'error'
                      ? 'bg-red-100 text-red-700'
                      : 'bg-gray-100 text-gray-500'
                  }`}>
                    {step.status === 'complete'
                      ? '✓ Complete'
                      : step.status === 'in-progress'
                      ? '⟳ In Progress'
                      : step.status === 'error'
                      ? '✗ Error'
                      : '⋯ Pending'}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Overall Status */}
      <div className="pt-6 border-t-2 border-gray-100">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-gray-600 mb-1">Overall Progress</p>
            <p className="text-gray-900">
              {completedSteps} / {totalSteps} steps completed
            </p>
          </div>
          <div className="flex-1 mx-8">
            <div className="h-4 bg-gray-200 rounded-full overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-green-500 via-blue-500 to-purple-500 transition-all duration-[2000ms] ease-out"
                style={{ width: `${progressPercent}%` }}
              />
            </div>
          </div>
          <div>
            {steps.every(s => s.status === 'complete') ? (
              <span className="px-6 py-3 bg-green-100 text-green-700 rounded-lg">
                ✓ All Steps Complete
              </span>
            ) : steps.some(s => s.status === 'error') ? (
              <span className="px-6 py-3 bg-red-100 text-red-700 rounded-lg">
                ✗ Error Occurred
              </span>
            ) : steps.some(s => s.status === 'in-progress') ? (
              <span className="px-6 py-3 bg-blue-100 text-blue-700 rounded-lg flex items-center gap-2">
                <Loader2 className="w-4 h-4 animate-spin" />
                In Progress...
              </span>
            ) : (
              <span className="px-6 py-3 bg-gray-100 text-gray-700 rounded-lg">
                ⋯ Pending
              </span>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
