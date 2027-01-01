import { ChevronDown, ChevronUp, CheckCircle2 } from 'lucide-react';
import type { BriefingStatus, ResearchCategory } from '../types';
import { glassStyle } from '../styles';

interface ResearchBriefingsProps {
  categories: ResearchCategory[];
  briefingStatus: BriefingStatus;
  isExpanded: boolean;
  onToggleExpand: () => void;
  isResetting: boolean;
}

const ResearchBriefings = ({
  categories,
  briefingStatus,
  isExpanded,
  onToggleExpand,
  isResetting
}: ResearchBriefingsProps) => {
  return (
    <div 
      className={`${glassStyle.card} transition-all duration-300 ease-in-out ${
        isResetting ? 'opacity-0 transform -translate-y-4' : 'opacity-100 transform translate-y-0'
      } font-sans`}
    >
      <div 
        className="flex items-center justify-between cursor-pointer"
        onClick={onToggleExpand}
      >
        <h2 className="text-xl font-semibold text-gray-900">
          Research Briefings
        </h2>
        <button className="text-gray-600 hover:text-gray-900 transition-colors">
          {isExpanded ? (
            <ChevronUp className="h-6 w-6" />
          ) : (
            <ChevronDown className="h-6 w-6" />
          )}
        </button>
      </div>

      <div className={`overflow-hidden transition-all duration-500 ease-in-out ${
        isExpanded ? 'mt-6 max-h-[1000px] opacity-100' : 'max-h-0 opacity-0'
      }`}>
        <div className={`grid grid-cols-1 sm:grid-cols-2 ${categories.length > 4 ? 'md:grid-cols-5' : 'md:grid-cols-4'} gap-4 px-1`}>
          {categories.map((category) => (
            <div 
              key={category} 
              className={`backdrop-filter backdrop-blur-lg bg-white/80 shadow-sm rounded-lg p-4 transition-all duration-500 ease-in-out relative ${
                briefingStatus[category] 
                  ? 'border border-[#2677FF] bg-gradient-to-br from-[#2677FF]/5 to-[#2677FF]/10 shadow-md'
                  : 'border border-gray-200 bg-white/80 hover:border-gray-300 hover:shadow-sm'
              } backdrop-blur-sm group`}
            >
              {/* Background decoration element (only visible when active) */}
              <div 
                className={`absolute inset-0 bg-[radial-gradient(circle_at_30%_20%,rgba(70,139,255,0.15),transparent_70%)] opacity-0 transition-opacity duration-700 ease-in-out rounded-lg ${
                  briefingStatus[category] ? 'opacity-100' : ''
                }`}
                style={{ pointerEvents: 'none' }}
              />
              
              <div className="relative z-10 flex items-center justify-between">
                <h3 className={`text-sm font-medium capitalize transition-all duration-500 ${
                  briefingStatus[category]
                    ? 'text-[#2677FF]'
                    : 'text-gray-700 group-hover:text-gray-900'
                }`}>{category}</h3>
                {briefingStatus[category] ? (
                  <CheckCircle2 className="h-4 w-4 text-[#2677FF] transition-all duration-300" />
                ) : (
                  <div className="h-4 w-4 rounded-full border border-gray-200 group-hover:border-gray-300 transition-all duration-300"></div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {!isExpanded && (
        <div className="mt-2 text-sm text-gray-600">
          {Object.values(briefingStatus).filter(Boolean).length} of {categories.length} briefings completed
        </div>
      )}
    </div>
  );
};

export default ResearchBriefings; 