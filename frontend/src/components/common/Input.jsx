import { forwardRef, useId } from 'react';

const Input = forwardRef(
  ({ label, error, helperText, id, className = '', ...props }, ref) => {
    const generatedId = useId();
    const inputId = id || generatedId;

    return (
      <div className="w-full">
        {label && (
          <label htmlFor={inputId} className="mb-1.5 block text-sm font-semibold text-ink">
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={inputId}
          className={`w-full min-h-11 rounded-xl border bg-surface px-3.5 py-2.5 text-base text-ink placeholder:text-muted transition-colors focus:border-forest focus:outline-none ${
            error ? 'border-red-600' : 'border-border'
          } ${className}`}
          aria-invalid={Boolean(error)}
          {...props}
        />
        {error && <p className="mt-1 text-sm font-medium text-red-700">{error}</p>}
        {!error && helperText && <p className="mt-1 text-sm text-muted">{helperText}</p>}
      </div>
    );
  },
);

Input.displayName = 'Input';

export default Input;
