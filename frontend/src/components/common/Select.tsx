interface SelectProps {
  label: string;
  value: string;
  options: { value: string; label: string }[];
  onChange: (value: string) => void;
}

/** Compact filter with an accessible but visually hidden label. */
export default function Select({
  label,
  value,
  options,
  onChange,
}: SelectProps) {
  return (
    <select
      aria-label={label}
      value={value}
      onChange={(event) => onChange(event.target.value)}
      className="min-w-0 max-w-full rounded-lg border border-[#303741] bg-[#191F27] px-3 py-2.5 text-sm text-[#F1F4F7] outline-none focus:border-[#65C99A]"
    >
      {options.map((option) => (
        <option key={option.value} value={option.value}>
          {option.label}
        </option>
      ))}
    </select>
  );
}
