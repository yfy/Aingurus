import { useState } from 'react';
import { useScenario } from '../context/ScenarioContext';
import { notifyTeams } from '../api/client';
import RiskGauge from '../components/RiskGauge';
import DecisionBadge from '../components/DecisionBadge';
import {
  Users,
  GitBranch,
  Brain,
  Bell,
  Loader2,
  CheckCircle,
  XCircle,
  TrendingUp,
  Shield,
  Smartphone,
} from 'lucide-react';

function StatCard({ icon: Icon, label, value, color = 'text-slate-100' }) {
  return (
    <div className="bg-slate-800/60 rounded-xl p-4 border border-slate-700/50">
      <div className="flex items-center gap-2 mb-2">
        <Icon size={16} className="text-slate-500" />
        <span className="text-xs text-slate-500 uppercase tracking-wider">
          {label}
        </span>
      </div>
      <div className={`text-2xl font-bold ${color}`}>{value}</div>
    </div>
  );
}

function SeverityBadge({ severity }) {
  const styles = {
    critical: 'bg-red-500/20 text-red-400 border-red-500/30',
    warning: 'bg-amber-500/20 text-amber-400 border-amber-500/30',
    normal: 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30',
  };
  return (
    <span
      className={`text-[10px] font-bold px-1.5 py-0.5 rounded border ${
        styles[severity] || styles.normal
      }`}
    >
      {(severity || 'normal').toUpperCase()}
    </span>
  );
}

function ScoreBar({ label, value, maxValue, color }) {
  const pct = maxValue > 0 ? Math.min(100, (value / maxValue) * 100) : 0;
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-slate-400">{label}</span>
        <span className="text-slate-300 font-mono">
          {typeof value === 'number' ? value.toFixed(2) : value}
        </span>
      </div>
      <div className="h-2 bg-slate-700 rounded-full overflow-hidden">
        <div
          className={`h-full rounded-full transition-all duration-700 ${color}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}

function PlatformDecisionCard({ platform, platformDecision }) {
  if (!platformDecision) return null;
  const { decision, score, should_halt_rollout, recommendation } = platformDecision;
  const icon = platform === 'android' ? '\ud83e\udd16' : '\ud83c\udf4e';
  const label = platform === 'android' ? 'Android' : 'iOS';
  const haltText = should_halt_rollout
    ? (decision === 'STOP' ? 'Rollout Halted' : 'Rollout Paused')
    : 'Rollout Active';
  const haltColor = should_halt_rollout
    ? (decision === 'STOP' ? 'text-red-400' : 'text-amber-400')
    : 'text-emerald-400';

  return (
    <div className="bg-slate-800/60 rounded-xl p-4 border border-slate-700/50 flex flex-col items-center">
      <span className="text-xs text-slate-500 uppercase tracking-wider mb-2">
        {icon} {label}
      </span>
      <RiskGauge score={score} size={80} />
      <div className="mt-2">
        <DecisionBadge decision={decision} size="sm" />
      </div>
      <span className={`text-[10px] mt-1 ${haltColor}`}>{haltText}</span>
      {recommendation && (
        <p className="text-[10px] text-slate-500 mt-2 text-center leading-tight">
          {recommendation}
        </p>
      )}
    </div>
  );
}

export default function DecisionDetail() {
  const { selectedScenario, analysisResult, explanationResult, loading } =
    useScenario();

  const [notifyLoading, setNotifyLoading] = useState(false);
  const [notifyResult, setNotifyResult] = useState(null);

  const handleNotify = async () => {
    setNotifyLoading(true);
    setNotifyResult(null);
    try {
      const result = await notifyTeams(selectedScenario);
      setNotifyResult(result);
    } catch (err) {
      setNotifyResult({
        notification_sent: false,
        reason: err.response?.data?.detail || err.message || 'Failed to send notification',
      });
    } finally {
      setNotifyLoading(false);
    }
  };

  if (loading && !analysisResult) {
    return (
      <div className="grid grid-cols-12 gap-6">
        {[1, 2, 3, 4].map((i) => (
          <div key={i} className="col-span-3">
            <div className="bg-slate-800/60 rounded-xl p-4 border border-slate-700/50 animate-pulse">
              <div className="h-3 bg-slate-700 rounded w-1/2 mb-3" />
              <div className="h-8 bg-slate-700 rounded w-2/3" />
            </div>
          </div>
        ))}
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
    affected_users,
    score_breakdown,
    platform_decisions = {},
  } = analysisResult;

  const breakdown = score_breakdown || {};
  const breakdownSignals = breakdown.top_signals || [];

  const maxBarValue = Math.max(
    breakdown.raw_score || 0,
    breakdown.boosted_score || 0,
    100
  );

  return (
    <div className="grid grid-cols-12 gap-6">
      {/* Top: Overall + Android + iOS */}
      <div className="col-span-4">
        <div className="bg-slate-800/60 rounded-xl p-4 border border-slate-700/50 flex flex-col items-center">
          <span className="text-xs text-slate-500 uppercase tracking-wider mb-2">
            Overall Risk Score
          </span>
          <RiskGauge score={score} size={100} />
          <div className="mt-2">
            <DecisionBadge decision={decision} size="md" />
          </div>
        </div>
      </div>
      <div className="col-span-4">
        <PlatformDecisionCard platform="android" platformDecision={platform_decisions.android} />
      </div>
      <div className="col-span-4">
        <PlatformDecisionCard platform="ios" platformDecision={platform_decisions.ios} />
      </div>

      {/* Stats row */}
      <div className="col-span-6">
        <StatCard
          icon={Users}
          label="Affected Users"
          value={affected_users ? `~${affected_users.toLocaleString('en-US')}` : '\u2014'}
        />
      </div>
      <div className="col-span-6">
        <StatCard
          icon={GitBranch}
          label="Correlations"
          value={`${correlation_count} (${correlated_sources.length} sources)`}
        />
      </div>

      {/* Score Breakdown */}
      <div className="col-span-6">
        <div className="bg-slate-800/60 rounded-xl p-5 border border-slate-700/50">
          <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
            <TrendingUp size={18} className="text-orange-400" />
            Score Breakdown
          </h3>

          <div className="space-y-4 mb-6">
            <ScoreBar
              label="Raw Score"
              value={breakdown.raw_score || 0}
              maxValue={maxBarValue}
              color="bg-slate-400"
            />
            <ScoreBar
              label="After Boost"
              value={breakdown.boosted_score || 0}
              maxValue={maxBarValue}
              color="bg-amber-500"
            />
            <ScoreBar
              label="Final Score (0-100)"
              value={breakdown.final_score || 0}
              maxValue={100}
              color={
                (breakdown.final_score || 0) >= 60
                  ? 'bg-red-500'
                  : (breakdown.final_score || 0) >= 30
                    ? 'bg-amber-500'
                    : 'bg-emerald-500'
              }
            />
          </div>

          <div className="text-xs text-slate-500 border-t border-slate-700/50 pt-3">
            Total signals: {breakdown.signal_count || 0} &middot; Normalization: log(1+boosted) &times; 11
          </div>

          {/* Breakdown Top Signals */}
          {breakdownSignals.length > 0 && (
            <div className="mt-4 pt-4 border-t border-slate-700/50">
              <p className="text-xs text-slate-500 uppercase tracking-wider mb-3">
                Score Contribution Ranking
              </p>
              <div className="space-y-2">
                {breakdownSignals.map((sig, i) => (
                  <div
                    key={i}
                    className="flex items-center gap-2 text-xs py-1"
                  >
                    <span className="text-slate-500 font-mono w-5 shrink-0">
                      {i + 1}.
                    </span>
                    <span className="text-[9px] font-mono bg-slate-700/50 px-1 py-0.5 rounded text-slate-500 uppercase shrink-0">
                      {sig.source}
                    </span>
                    <span className="text-slate-300 truncate flex-1">
                      {sig.metric_name}
                    </span>
                    <span className="text-slate-500 font-mono shrink-0">
                      w:{sig.weight}
                    </span>
                    <span className="text-slate-400 font-mono shrink-0">
                      {sig.pct_change > 0 ? '+' : ''}
                      {sig.pct_change?.toFixed(1)}%
                    </span>
                    <span className="text-orange-400 font-mono font-semibold shrink-0">
                      {sig.score?.toFixed(3)}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Triggering Signal Cards */}
      <div className="col-span-6">
        <div className="bg-slate-800/60 rounded-xl p-5 border border-slate-700/50">
          <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
            <Shield size={18} className="text-amber-400" />
            Triggering Signals
          </h3>

          {top_signals.length > 0 ? (
            <div className="space-y-3">
              {top_signals.map((sig, i) => (
                <div
                  key={i}
                  className="bg-slate-700/20 rounded-lg p-3 border border-slate-700/30"
                >
                  <div className="flex items-center justify-between mb-1.5">
                    <div className="flex items-center gap-2">
                      <span className="text-[10px] font-mono bg-slate-700/50 px-1.5 py-0.5 rounded text-slate-400 uppercase">
                        {sig.source}
                      </span>
                      <span className="text-sm text-slate-200 font-medium">
                        {sig.metric}
                      </span>
                    </div>
                    <SeverityBadge severity={sig.severity} />
                  </div>
                  <div className="flex items-center justify-between text-xs">
                    <span className="text-slate-500">
                      {sig.segment !== 'all' ? sig.segment : 'Overall'}
                    </span>
                    <span
                      className={`font-mono font-semibold ${
                        sig.severity === 'critical'
                          ? 'text-red-400'
                          : sig.severity === 'warning'
                            ? 'text-amber-400'
                            : 'text-emerald-400'
                      }`}
                    >
                      {sig.change}
                    </span>
                  </div>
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

      {/* AI Full Report */}
      <div className="col-span-8">
        <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
          <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
            <Brain size={18} className="text-orange-400" />
            AI Full Report
            {explanationResult && (
              <span className="text-xs text-slate-500 font-normal ml-1">
                {explanationResult.gemini_used ? '(Gemini)' : '(Template)'}
              </span>
            )}
          </h3>

          {explanationResult?.short_summary && (
            <div className="bg-slate-700/30 rounded-lg p-3 mb-4 border border-slate-700/30">
              <p className="text-xs text-slate-500 uppercase tracking-wider mb-1">
                Summary
              </p>
              <p className="text-sm text-slate-300">
                {explanationResult.short_summary}
              </p>
            </div>
          )}

          {explanationResult?.explanation ? (
            <div className="text-sm text-slate-300 leading-relaxed whitespace-pre-wrap">
              {explanationResult.explanation}
            </div>
          ) : (
            <div className="animate-pulse space-y-3">
              <div className="h-3 bg-slate-700 rounded w-full" />
              <div className="h-3 bg-slate-700 rounded w-5/6" />
              <div className="h-3 bg-slate-700 rounded w-4/6" />
            </div>
          )}
        </div>
      </div>

      {/* Teams Notification */}
      <div className="col-span-4">
        <div className="bg-slate-800/60 rounded-xl p-6 border border-slate-700/50">
          <h3 className="text-slate-100 font-semibold mb-4 flex items-center gap-2">
            <Bell size={18} className="text-blue-400" />
            Teams Notification
          </h3>

          <p className="text-sm text-slate-400 mb-4">
            Send the analysis result as an Adaptive Card to a Microsoft Teams channel.
          </p>

          <button
            onClick={handleNotify}
            disabled={notifyLoading}
            className={`
              w-full flex items-center justify-center gap-2 px-4 py-3 rounded-lg
              font-medium text-sm transition-colors cursor-pointer
              ${
                notifyLoading
                  ? 'bg-slate-700 text-slate-500 cursor-not-allowed'
                  : 'bg-blue-600/20 text-blue-400 border border-blue-500/30 hover:bg-blue-600/30'
              }
            `}
          >
            {notifyLoading ? (
              <>
                <Loader2 size={16} className="animate-spin" />
                Sending...
              </>
            ) : (
              <>
                <Bell size={16} />
                Notify Teams
              </>
            )}
          </button>

          {/* Notification result */}
          {notifyResult && (
            <div
              className={`mt-4 p-3 rounded-lg border text-sm ${
                notifyResult.notification_sent
                  ? 'bg-emerald-500/10 border-emerald-500/30 text-emerald-400'
                  : 'bg-amber-500/10 border-amber-500/30 text-amber-400'
              }`}
            >
              <div className="flex items-center gap-2 mb-1">
                {notifyResult.notification_sent ? (
                  <CheckCircle size={14} />
                ) : (
                  <XCircle size={14} />
                )}
                <span className="font-medium">
                  {notifyResult.notification_sent
                    ? 'Sent successfully'
                    : 'Failed to send'}
                </span>
              </div>
              <p className="text-xs opacity-80">{notifyResult.reason}</p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
