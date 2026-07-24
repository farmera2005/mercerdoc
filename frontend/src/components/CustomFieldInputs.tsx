import type { CustomField } from "../types";

export function CustomFieldInput({
  field,
  value,
  onChange,
}: {
  field: CustomField;
  value: string;
  onChange: (value: string) => void;
}) {
  const id = `custom-field-${field.id}`;
  if (field.field_type === "dropdown") {
    return (
      <select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">&mdash;</option>
        {field.options.map((opt) => (
          <option key={opt} value={opt}>
            {opt}
          </option>
        ))}
      </select>
    );
  }
  if (field.field_type === "number") {
    return <input id={id} type="number" step="any" value={value} onChange={(e) => onChange(e.target.value)} />;
  }
  if (field.field_type === "date") {
    return <input id={id} type="date" value={value} onChange={(e) => onChange(e.target.value)} />;
  }
  return <input id={id} type="text" value={value} onChange={(e) => onChange(e.target.value)} />;
}

export function CustomFieldsFormGroup({
  fields,
  values,
  onChange,
}: {
  fields: CustomField[];
  values: Record<string, string>;
  onChange: (fieldId: string, value: string) => void;
}) {
  if (fields.length === 0) return null;
  return (
    <>
      {fields.map((field) => (
        <div className="form-group" key={field.id}>
          <label htmlFor={`custom-field-${field.id}`}>{field.label}</label>
          <CustomFieldInput field={field} value={values[field.id] ?? ""} onChange={(v) => onChange(field.id, v)} />
        </div>
      ))}
    </>
  );
}
