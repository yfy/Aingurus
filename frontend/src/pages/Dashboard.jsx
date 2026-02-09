import { useScenario } from '../context/ScenarioContext';
import RiskGauge from '../components/RiskGauge';
import DecisionBadge from '../components/DecisionBadge';
import PlatformCards from '../components/PlatformCards';
import { AlertTriangle, RefreshCw, Brain } from 'lucide-react';

function SignalStatusIcon({ change }) {
  const num = parseFloat(change);
  if (isNaN(num)) return null;
  const abs = Math.abs(num);
  if (abs >= 50) return <span className="w-2 h-2 rounded-full bg-red-500 shrink-0" />;
  if (abs >= 15) return <span className="w-2 h-2 rounded-full bg-amber-500 shrink-0" />;
  return <span className="w-2 h-2 rounded-full bg-emerald-500 shrink-0" />;
}

function getChangeColor(change) {
  const num = parseFloat(change);
  if (isNaN(num)) return 'text-slate-400';
  const abs = Math.abs(num);
  if (abs >= 50) return 'text-red-400';
  if (abs >= 15) return 'text-amber-400';
  return 'text-emerald-400';
}

function SkeletonCard({ className = '' }) {
  return (
    <div className={`bg-slate-800/60 rounded-xl p-6 border border-slate-700/50 ${className}`}>
      <div className="animate-pulse space-y-4">
        <div className="h-4 bg-slate-700 rounded w-1/3" />
        <div className="h-8 bg-slate-700 rounded w-1/2" />
        <div className="space-y-2">
          <div className="h-3 bg-slate-700 rounded" />
          <div className="h-3 bg-slate-700 rounded w-5/6" />
          <div className="h-3 bg-slate-700 rounded w-4/6" />
        </div>
      </div>
    </div>
  );
}

export default function Dashboard() {
  const {
    analysisResult,
    explanationResult,
    loading,
    error,
    refreshAnalysis,
  } = useScenario();

  // Loading state
  if (loading && !analysisResult) {
    return (
      <div className="grid grid-cols-12 gap-6">
        <div className="col-span-4">
          <SkeletonCard className="h-80" />
        </div>
        <div className="col-span-8 space-y-6">
          <div className="grid grid-cols-2 gap-4">
            <SkeletonCard className="h-44" />
            <SkeletonCard className="h-44" />
          </div>
          <SkeletonCard className="h-48" />
        </div>
        <div className="col-span-12">
          <SkeletonCard className="h-40" />
        </div>
      </div>
    );
  }

  // Error state
  if (error) {
    return (
      <div className="bg-red-500/10 border border-red-500/30 rounded-xl p-6">
        <div className="flex items-start gap-3">
          <AlertTriangle size={24} className="text-red-400 shrink-0 mt-0.5" />
          <div>
            <h3 className="text-red-400 font-semibold text-lg">
              Connection Error
            </h3>
            <p className="text-red-300/80 mt-1 text-sm">{error}</p>
            <button
              onClick={refreshAnalysis}
              className="mt-4 flex items-center gap-2 px-4 py-2 bg-red-500/20 hover:bg-red-500/30 text-red-400 rounded-lg text-sm transition-colors cursor-pointer"
            >
              <RefreshCw size={14} />
              Retry
            </button>
          </div>
        </div>
      </div>
    );
  }

  if (!analysisResult) return null;

  const {
    score,
    decision,
    top_signals = [],
    correlation_count,
    correlated_sources = [],
    affected_platforms = [],
    affected_segments = [],
    affected_users,
  } = analysisResult;

  return (
    <div className="grid grid-cols-12 gap-6">
      {/* Left: Risk Gauge + Decision Badge */}
      <div className="col-span-4 space-y-6">
        <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50 flex flex-col items-center">
          <RiskGauge score={score} size={200} />
          <div className="mt-4">
            <DecisionBadge decision={decision} size="lg" />
          </div>
          <p className="text-slate-400 mt-3 text-sm">
            v12.3.1 &rarr; v12.3.2
          </p>

          {/* Summary Info */}
          <div className="mt-4 w-full space-y-2 pt-4 border-t border-slate-700/50">
            <div className="flex justify-between text-sm">
              <span className="text-slate-500">Correlations</span>
              <span className="text-slate-300">{correlation_count}</span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-slate-500">Correlated Sources</span>
              <span className="text-slate-300">
                {correlated_sources.length > 0
                  ? correlated_sources.join(', ')
                  : '\u2014'}
              </span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-slate-500">Platforms</span>
              <span className="text-slate-300">
                {affected_platforms.length > 0
                  ? affected_platforms.join(', ')
                  : '\u2014'}
              </span>
            </div>
            <div className="flex justify-between text-sm">
              <span className="text-slate-500">Affected Users</span>
              <span className="text-slate-300">
                {affected_users
                  ? `~${affected_users.toLocaleString('en-US')}`
                  : '\u2014'}
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Right: Platform Cards + Signals */}
      <div className="col-span-8 space-y-6">
        {/* Platform Cards */}
        <div className="grid grid-cols-2 gap-4">
          <PlatformCards analysisResult={analysisResult} />
        </div>

        {/* Triggering Signals */}
        <div className="bg-slate-800/60 rounded-xl p-5 border border-slate-700/50">
          <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
            <AlertTriangle size={18} className="text-amber-400" />
            Triggering Signals
          </h3>

          {top_signals.length > 0 ? (
            <div className="space-y-2">
              {top_signals.map((sig, i) => (
                <div
                  key={i}
                  className="flex items-center gap-3 py-2 px-3 rounded-lg bg-slate-700/20 hover:bg-slate-700/40 transition-colors"
                >
                  <SignalStatusIcon change={sig.change} />
                  <span className="text-[10px] font-mono bg-slate-700/50 px-1.5 py-0.5 rounded text-slate-400 uppercase shrink-0">
                    {sig.source}
                  </span>
                  <span className="text-sm text-slate-200 flex-1 truncate">
                    {sig.metric}
                  </span>
                  <span
                    className={`text-sm font-mono font-semibold shrink-0 ${getChangeColor(
                      sig.change
                    )}`}
                  >
                    {sig.change}
                  </span>
                  <span className="text-xs text-slate-500 shrink-0 max-w-32 truncate">
                    {sig.segment !== 'all' ? sig.segment : ''}
                  </span>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-emerald-400">
              No anomalies detected.
            </p>
          )}
        </div>
      </div>

      {/* Bottom: AI Assessment */}
      <div className="col-span-12">
        <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
          <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
            <Brain size={18} className="text-orange-400" />
            AI Assessment
            {explanationResult && (
              <span className="text-xs text-slate-500 font-normal ml-1">
                {explanationResult.gemini_used ? '(Gemini)' : '(Template)'}
              </span>
            )}
          </h3>

          {loading && !explanationResult ? (
            <div className="animate-pulse space-y-3">
              <div className="h-3 bg-slate-700 rounded w-full" />
              <div className="h-3 bg-slate-700 rounded w-5/6" />
              <div className="h-3 bg-slate-700 rounded w-4/6" />
              <div className="h-3 bg-slate-700 rounded w-full" />
              <div className="h-3 bg-slate-700 rounded w-3/6" />
            </div>
          ) : explanationResult?.explanation ? (
            <div className="text-sm text-slate-300 leading-relaxed whitespace-pre-wrap">
              {explanationResult.explanation}
            </div>
          ) : (
            <p className="text-sm text-slate-500">
              Loading explanation...
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
