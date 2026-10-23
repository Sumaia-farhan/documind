import { forwardRef, useId, type SelectHTMLAttributes } from "react";

type Props = SelectHTMLAttributes<HTMLSelectElement> & { label: string };

export const Select = forwardRef<HTMLSelectElement, Props>(function Select({ label, id, children, ...props }, ref) {
  const autoId = useId();
  const selectId = id ?? props.name ?? autoId;
  return (
    <div className="space-y-1">
      <label htmlFor={selectId} className="block text-sm font-medium text-slate-700">
        {label}
      </label>
      <select
        ref={ref}
        id={selectId}
        className="block w-full rounded-md border border-slate-300 bg-white px-3 py-2 text-sm shadow-sm focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
        {...props}
      >
        {children}
      </select>
    </div>
  );
});
