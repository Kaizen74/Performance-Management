import { ButtonHTMLAttributes, InputHTMLAttributes, ReactNode, SelectHTMLAttributes, useId } from 'react';

export const CARD = 'bg-white rounded-lg shadow-sm border border-slate-200 p-6';
const FIELD = 'w-full px-3 py-2 min-h-[44px] bg-white border border-slate-300 rounded-lg text-slate-900';

const BUTTONS = {
  primary: 'bg-brand-primary text-white hover:bg-brand-hover',
  secondary: 'bg-white border border-slate-300 text-slate-700 hover:bg-slate-50',
  outline: 'bg-white border border-brand-primary text-brand-primary hover:bg-brand-subtle',
  danger: 'bg-white border border-rose-300 text-rose-800 hover:bg-rose-50',
};

export function Button({
  kind = 'primary', className = '', ...rest
}: ButtonHTMLAttributes<HTMLButtonElement> & { kind?: keyof typeof BUTTONS }) {
  return (
    <button
      type="button"
      {...rest}
      className={`px-4 py-2 min-h-[44px] rounded-lg text-sm font-medium transition-colors disabled:bg-slate-100 disabled:text-slate-500 disabled:border-slate-200 disabled:cursor-not-allowed ${BUTTONS[kind]} ${className}`}
    />
  );
}

export function Field({ label, hint, ...rest }: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string }) {
  const id = useId();
  return (
    <div className="text-sm">
      <label htmlFor={id} className="block font-medium text-slate-700 mb-1">{label}</label>
      <input {...rest} id={id} aria-describedby={hint && `${id}-hint`} className={FIELD} />
      {hint && <p id={`${id}-hint`} className="text-slate-600 mt-1">{hint}</p>}
    </div>
  );
}

export function Select({ label, children, ...rest }: SelectHTMLAttributes<HTMLSelectElement> & { label: string; children: ReactNode }) {
  return (
    <label className="block text-sm">
      <span className="block font-medium text-slate-700 mb-1">{label}</span>
      <select {...rest} className={FIELD}>{children}</select>
    </label>
  );
}

export function Problem({ children }: { children: ReactNode }) {
  return (
    <p role="alert" className="text-sm text-rose-800 bg-rose-50 border border-rose-200 rounded-lg px-4 py-3">
      <span aria-hidden="true">⚠ </span>
      {children}
    </p>
  );
}
