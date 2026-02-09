import { Loader2 } from 'lucide-react';
import { useScenario } from '../context/ScenarioContext';

const SCENARIOS = [
  {
    name: 'scenario_a',
    label: 'Normal Rollout',
    decision: 'CONTINUE',
    decisionColor: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
    platforms: { android: 'CONTINUE', ios: 'CONTINUE' },
  },
  {
    name: 'scenario_b',
    label: 'Silent Degradation',
    decision: 'PAUSE',
    decisionColor: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
    platforms: { android: 'PAUSE', ios: 'PAUSE' },
  },
  {
    name: 'scenario_c',
    label: 'Critical Failure',
    decision: 'STOP',
    decisionColor: 'bg-red-500/20 text-red-400 border-red-500/30',
    platforms: { android: 'STOP', ios: 'STOP' },
  },
  {
    name: 'scenario_d',
    label: 'Android-Only Failure',
    decision: 'STOP',
    decisionColor: 'bg-red-500/20 text-red-400 border-red-500/30',
    platforms: { android: 'STOP', ios: 'CONTINUE' },
  },
  {
    name: 'scenario_e',
    label: 'iOS-Only Degradation',
    decision: 'PAUSE',
    decisionColor: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
    platforms: { android: 'CONTINUE', ios: 'PAUSE' },
  },
];

const PLAT_DECISION_ICON = {
  CONTINUE: '\u2705',
  PAUSE: '\u26a0\ufe0f',
  STOP: '\u26d4',
};

export default function ScenarioSelector() {
  const { selectedScenario, selectScenario, loading } = useScenario();

  return (
    <div className="space-y-2">
      <p className="text-xs text-slate-500 uppercase tracking-wider mb-2 px-1">
        Scenario
      </p>
      {SCENARIOS.map((scenario) => {
        const isActive = selectedScenario === scenario.name;
        return (
          <button
            key={scenario.name}
            onClick={() => selectScenario(scenario.name)}
            disabled={loading}
            className={`
              w-full text-left px-3 py-2.5 rounded-lg transition-all duration-200
              flex items-center justify-between
              ${loading ? 'opacity-50 cursor-not-allowed' : 'cursor-pointer'}
              ${
                isActive
                  ? 'ring-2 ring-orange-500 bg-slate-800'
                  : 'bg-slate-800/50 hover:bg-slate-700/50'
              }
            `}
          >
            <div className="flex items-center gap-2 min-w-0">
              {loading && isActive ? (
                <Loader2 size={14} className="animate-spin text-orange-400 shrink-0" />
              ) : (
                <div
                  className={`w-2 h-2 rounded-full shrink-0 ${
                    isActive ? 'bg-orange-500' : 'bg-slate-600'
                  }`}
                />
              )}
              <div className="min-w-0">
                <span
                  className={`text-sm truncate block ${
                    isActive ? 'text-slate-100 font-medium' : 'text-slate-400'
                  }`}
                >
                  {scenario.label}
                </span>
                {/* Platform mini-badges */}
                <div className="flex items-center gap-1.5 mt-0.5">
                  <span className="text-[9px] text-slate-500">
                    {PLAT_DECISION_ICON[scenario.platforms.android]} Android
                  </span>
                  <span className="text-[9px] text-slate-500">
                    {PLAT_DECISION_ICON[scenario.platforms.ios]} iOS
                  </span>
                </div>
              </div>
            </div>
            <span
              className={`
                text-[10px] font-bold px-1.5 py-0.5 rounded border shrink-0 ml-2
                ${scenario.decisionColor}
              `}
            >
              {scenario.decision}
            </span>
          </button>
        );
      })}
    </div>
  );
}
