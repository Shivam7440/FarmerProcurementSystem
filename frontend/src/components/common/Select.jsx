import { forwardRef, useId } from 'react';

const Select = forwardRef(
  ({ label, error, helperText, options = [], placeholder, id, className = '', children, ...props }, ref) => {
    const generatedId = useId();
    const selectId = id || generatedId;

    return (
      <div className="w-full">
        {label && (
          <label htmlFor={selectId} className="mb-1.5 block text-sm font-semibold text-ink">
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={selectId}
          className={`w-full min-h-11 rounded-xl border bg-surface px-3.5 py-2.5 text-base text-ink transition-colors focus:border-forest focus:outline-none ${
            error ? 'border-red-600' : 'border-border'
          } ${className}`}
          aria-invalid={Boolean(error)}
          {...props}
        >
          {placeholder && <option value="">{placeholder}</option>}
          {children ||
            options.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
        </select>
        {error && <p className="mt-1 text-sm font-medium text-red-700">{error}</p>}
        {!error && helperText && <p className="mt-1 text-sm text-muted">{helperText}</p>}
      </div>
    );
  },
);

Select.displayName = 'Select';

export default Select;
