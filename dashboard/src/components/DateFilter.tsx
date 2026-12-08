type Props = {
  id: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
};

/** A date filter that reads "Any date" while empty, like the other filters, not "mm/dd/yyyy". */
export function DateFilter({ id, label, value, onChange }: Props) {
  return (
    <label className="field">
      {label}
      <span className={value ? "datebox" : "datebox empty"}>
        <input
          id={id}
          type="date"
          aria-label={label}
          value={value}
          onChange={(e) => onChange(e.target.value)}
          onClick={(e) => {
            // The whole box opens the calendar, not only the small icon.
            try {
              e.currentTarget.showPicker();
            } catch {
              // Older browsers have no showPicker: the icon and typing still work.
            }
          }}
        />
        {value ? null : (
          <span className="datebox-hint" aria-hidden="true">
            Any date
          </span>
        )}
      </span>
    </label>
  );
}
