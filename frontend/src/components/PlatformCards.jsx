import { Smartphone, Tablet, CheckCircle } from 'lucide-react';
import DecisionBadge from './DecisionBadge';

const PLATFORM_CONFIG = {
  android: {
    label: 'Android',
    icon: '\ud83e\udd16',
    LucideIcon: Smartphone,
  },
  ios: {
    label: 'iOS',
    icon: '\ud83c\udf4e',
    LucideIcon: Tablet,
  },
};

const DECISION_BORDER = {
  CONTINUE: 'border-emerald-500/40',
  PAUSE: 'border-amber-500/40',
  STOP: 'border-red-500/40',
};

function getChangeColor(change) {
  if (!change) return 'text-slate-400';
  const num = parseFloat(change);
  if (isNaN(num)) return 'text-slate-400';
  const abs = Math.abs(num);
  if (abs >= 50) return 'text-red-400';
  if (abs >= 15) return 'text-amber-400';
  return 'text-emerald-400';
}

function RolloutStatus({ decision }) {
  if (decision === 'STOP')
    return <span className="text-[10px] text-red-400">Rollout Halted</span>;
  if (decision === 'PAUSE')
    return <span className="text-[10px] text-amber-400">Rollout Paused</span>;
  return <span className="text-[10px] text-emerald-400">Rollout Active</span>;
}

function PlatformCard({ platform, platformDecision }) {
  const config = PLATFORM_CONFIG[platform] || PLATFORM_CONFIG.android;
  const decision = platformDecision?.decision || 'CONTINUE';
  const score = platformDecision?.score ?? 0;
  const topSignals = platformDecision?.top_signals || [];
  const segments = platformDecision?.affected_segments || [];
  const recommendation = platformDecision?.recommendation || '';
  const borderColor = DECISION_BORDER[decision] || DECISION_BORDER.CONTINUE;

  return (
    <div className={`bg-slate-800/60 rounded-xl p-5 border-2 ${borderColor}`}>
      {/* Platform header */}
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <span className="text-xl">{config.icon}</span>
          <h3 className="text-slate-100 font-semibold">{config.label}</h3>
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-400 font-mono">{score}/100</span>
          <DecisionBadge decision={decision} size="xs" />
        </div>
      </div>

      {/* Rollout status */}
      <div className="mb-3">
        <RolloutStatus decision={decision} />
      </div>

      {/* Top signals or clean state */}
      {topSignals.length > 0 ? (
        <div className="space-y-2">
          {topSignals.slice(0, 3).map((sig, i) => (
            <div
              key={i}
              className="flex items-center justify-between text-sm"
            >
              <div className="flex items-center gap-2 min-w-0">
                <span className="text-[10px] font-mono bg-slate-700/50 px-1.5 py-0.5 rounded text-slate-400 shrink-0">
                  {sig.source}
                </span>
                <span className="text-slate-300 truncate">
                  {sig.metric_name}
                </span>
              </div>
              <span className={`font-mono font-semibold shrink-0 ml-2 ${getChangeColor(String(sig.pct_change))}`}>
                {sig.pct_change > 0 ? '+' : ''}
                {sig.pct_change?.toFixed(1)}%
              </span>
            </div>
          ))}
        </div>
      ) : (
        <div className="flex items-center gap-2 text-emerald-400 text-sm">
          <CheckCircle size={16} />
          <span>No issues detected</span>
        </div>
      )}

      {/* Bottom: affected segments + recommendation */}
      <div className="mt-4 pt-3 border-t border-slate-700/50 space-y-1">
        {segments.length > 0 && (
          <p className="text-xs text-slate-500">
            {segments.length} segment(s) affected
          </p>
        )}
        {recommendation && (
          <p className="text-[10px] text-slate-500 leading-tight">
            {recommendation}
          </p>
        )}
      </div>
    </div>
  );
}

export default function PlatformCards({ analysisResult }) {
  if (!analysisResult) return null;

  const platformDecisions = analysisResult.platform_decisions || {};

  return (
    <>
      <PlatformCard
        platform="android"
        platformDecision={platformDecisions.android}
      />
      <PlatformCard
        platform="ios"
        platformDecision={platformDecisions.ios}
      />
    </>
  );
}
