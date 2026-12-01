import { Loader2 } from 'lucide-react';

const VARIANTS = {
  primary: 'bg-forest text-white hover:bg-forest-dark border-transparent',
  lime: 'bg-lime text-forest-dark hover:bg-lime-soft border-transparent font-semibold',
  secondary: 'bg-surface text-ink border-border hover:bg-cream',
  outlineLight: 'bg-white/10 text-white border-white/30 hover:bg-white/20',
  danger: 'bg-red-700 text-white hover:bg-red-800 border-transparent',
  ghost: 'bg-transparent text-forest hover:bg-forest/10 border-transparent',
};

const SIZES = {
  sm: 'px-3 py-1.5 text-sm min-h-9',
  md: 'px-4 py-2.5 text-base min-h-11',
  lg: 'px-5 py-3 text-base min-h-12',
};

const Button = ({
  children,
  variant = 'primary',
  size = 'md',
  isLoading = false,
  disabled = false,
  type = 'button',
  className = '',
  ...props
}) => {
  return (
    <button
      type={type}
      disabled={disabled || isLoading}
      className={`inline-flex items-center justify-center gap-2 rounded-xl border font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-60 cursor-pointer ${VARIANTS[variant] || VARIANTS.primary} ${SIZES[size] || SIZES.md} ${className}`}
      {...props}
    >
      {isLoading && <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" />}
      {children}
    </button>
  );
};

export default Button;
