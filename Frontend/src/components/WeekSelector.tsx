import { ChevronLeft, ChevronRight, Calendar } from 'lucide-react';

interface Props {
  currentWeek: string;
  onWeekChange: (week: string) => void;
  availableWeeks: string[];
  weekPeriod?: number;
  onWeekPeriodChange?: (period: number) => void;
}

export function WeekSelector({ currentWeek, onWeekChange, availableWeeks, weekPeriod, onWeekPeriodChange }: Props) {
  const parseWeek = (weekString: string) => {
    if (!weekString) {
      const now = new Date();
      return { year: now.getFullYear(), week: 1 };
    }
    // Handle aggregated week format: "2025-W38 to 2025-W40 (3 weeks)"
    if (weekString.includes(' to ')) {
      const parts = weekString.split(' to ');
      const [year, week] = parts[0].split('-W');
      return { year: parseInt(year), week: parseInt(week) };
    }
    const [year, week] = weekString.split('-W');
    return { year: parseInt(year), week: parseInt(week) };
  };

  const formatWeekDisplay = (weekString: string, period: number = 1) => {
    // For multi-week periods, calculate the start week
    if (period > 1) {
      const { year, week } = parseWeek(weekString);
      const endDate = getDateOfISOWeek(week, year);
      endDate.setDate(endDate.getDate() + 6); // End of current week
      
      // Calculate start week (go back period-1 weeks)
      const startWeekNum = Math.max(1, week - period + 1);
      const startDate = getDateOfISOWeek(startWeekNum, year);
      
      const startWeekStr = `${year}-W${String(startWeekNum).padStart(2, '0')}`;
      const endWeekStr = weekString;
      
      return {
        weekNumber: `${period}-Week Period (${startWeekStr} to ${endWeekStr})`,
        dateRange: `${formatDate(startDate)} - ${formatDate(endDate)}`,
      };
    }
    
    // Handle single week format: "2025-W40"
    const { year, week } = parseWeek(weekString);
    const date = getDateOfISOWeek(week, year);
    const endDate = new Date(date);
    endDate.setDate(date.getDate() + 6);
    
    return {
      weekNumber: `${year} Week ${week}`,
      dateRange: `${formatDate(date)} - ${formatDate(endDate)}`,
    };
  };

  const getDateOfISOWeek = (week: number, year: number) => {
    const simple = new Date(year, 0, 1 + (week - 1) * 7);
    const dow = simple.getDay();
    const ISOweekStart = simple;
    if (dow <= 4) ISOweekStart.setDate(simple.getDate() - simple.getDay() + 1);
    else ISOweekStart.setDate(simple.getDate() + 8 - simple.getDay());
    return ISOweekStart;
  };

  const formatDate = (date: Date) => {
    return date.toLocaleDateString('en-US', {
      month: '2-digit',
      day: '2-digit',
    });
  };

  const handlePreviousWeek = () => {
    const currentIndex = availableWeeks.indexOf(currentWeek);
    if (currentIndex > 0) {
      onWeekChange(availableWeeks[currentIndex - 1]);
    }
  };

  const handleNextWeek = () => {
    const currentIndex = availableWeeks.indexOf(currentWeek);
    if (currentIndex < availableWeeks.length - 1) {
      onWeekChange(availableWeeks[currentIndex + 1]);
    }
  };

  const handleWeekSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onWeekChange(e.target.value);
  };

  const handleWeekPeriodChange = (e: React.ChangeEvent<HTMLSelectElement>) => {
    if (onWeekPeriodChange) {
      onWeekPeriodChange(parseInt(e.target.value));
    }
  };

  const display = formatWeekDisplay(currentWeek, weekPeriod || 1);
  const currentIndex = availableWeeks.indexOf(currentWeek);
  const isFirstWeek = currentIndex === 0;
  const isLastWeek = currentIndex === availableWeeks.length - 1;

  return (
    <div className="flex items-center gap-4">
      {/* Week Navigation */}
      <div className="flex items-center gap-2">
        <button
          onClick={handlePreviousWeek}
          disabled={isFirstWeek}
          className="p-2 rounded-lg border border-gray-300 hover:bg-gray-50 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          title="Previous week"
        >
          <ChevronLeft className="w-5 h-5 text-gray-600" />
        </button>

        {/* Current Week Display */}
        <div className="px-4 py-2 bg-blue-50 border border-blue-200 rounded-lg min-w-[280px]">
          <div className="flex items-center gap-2 mb-1">
            <Calendar className="w-4 h-4 text-blue-600" />
            <p className="text-blue-900">{display.weekNumber}</p>
          </div>
          <p className="text-blue-600">{display.dateRange}</p>
        </div>

        <button
          onClick={handleNextWeek}
          disabled={isLastWeek}
          className="p-2 rounded-lg border border-gray-300 hover:bg-gray-50 transition-colors disabled:opacity-50 disabled:cursor-not-allowed"
          title="Next week"
        >
          <ChevronRight className="w-5 h-5 text-gray-600" />
        </button>
      </div>

      {/* Week Dropdown */}
      <div className="relative">
        <select
          value={currentWeek}
          onChange={handleWeekSelect}
          className="px-4 py-2 pr-8 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white text-gray-900 appearance-none cursor-pointer"
        >
          {availableWeeks
            .sort((a, b) => b.localeCompare(a))
            .map((week) => {
              const display = formatWeekDisplay(week);
              return (
                <option key={week} value={week}>
                  {display.weekNumber} ({display.dateRange})
                </option>
              );
            })}
        </select>
        <div className="absolute right-2 top-1/2 -translate-y-1/2 pointer-events-none">
          <svg
            className="w-4 h-4 text-gray-600"
            fill="none"
            stroke="currentColor"
            viewBox="0 0 24 24"
          >
            <path
              strokeLinecap="round"
              strokeLinejoin="round"
              strokeWidth={2}
              d="M19 9l-7 7-7-7"
            />
          </svg>
        </div>
      </div>

      {/* Week Period Dropdown */}
      {onWeekPeriodChange && (
        <div className="relative">
          <select
            value={weekPeriod}
            onChange={handleWeekPeriodChange}
            className="px-4 py-2 pr-8 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-blue-500 bg-white text-gray-900 appearance-none cursor-pointer"
          >
            <option value={1}>Single Week</option>
            <option value={2}>2-Week Rolling</option>
            <option value={3}>3-Week Rolling</option>
            <option value={4}>4-Week Rolling</option>
          </select>
          <div className="absolute right-2 top-1/2 -translate-y-1/2 pointer-events-none">
            <svg
              className="w-4 h-4 text-gray-600"
              fill="none"
              stroke="currentColor"
              viewBox="0 0 24 24"
            >
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                strokeWidth={2}
                d="M19 9l-7 7-7-7"
              />
            </svg>
          </div>
        </div>
      )}
    </div>
  );
}
