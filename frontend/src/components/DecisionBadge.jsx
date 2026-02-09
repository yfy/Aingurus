import { CheckCircle, PauseCircle, XCircle } from 'lucide-react';

const DECISION_CONFIG = {
  CONTINUE: {
    label: 'CONTINUE',
    bg: 'bg-emerald-500/20',
    text: 'text-emerald-400',
    border: 'border-emerald-500/30',
    Icon: CheckCircle,
  },
  PAUSE: {
    label: 'PAUSE',
    bg: 'bg-amber-500/20',
    text: 'text-amber-400',
    border: 'border-amber-500/30',
    Icon: PauseCircle,
  },
  STOP: {
    label: 'STOP',
    bg: 'bg-red-500/20',
    text: 'text-red-400',
    border: 'border-red-500/30',
    Icon: XCircle,
  },
};

const SIZE_CLASSES = {
  sm: 'text-xs px-2 py-1 rounded-md gap-1',
  md: 'text-base px-4 py-2 rounded-lg gap-2',
  lg: 'text-2xl px-6 py-3 rounded-xl gap-3',
};

const ICON_SIZES = {
  sm: 12,
  md: 18,
  lg: 28,
};

export default function DecisionBadge({ decision, size = 'md' }) {
  const config = DECISION_CONFIG[decision] || DECISION_CONFIG.CONTINUE;
  const sizeClass = SIZE_CLASSES[size] || SIZE_CLASSES.md;
  const iconSize = ICON_SIZES[size] || ICON_SIZES.md;
  const IconComponent = config.Icon;

  return (
    <div
      className={`
        inline-flex items-center font-bold border
        ${config.bg} ${config.text} ${config.border} ${sizeClass}
      `}
    >
      <IconComponent size={iconSize} />
      <span>{config.label}</span>
    </div>
  );
}
