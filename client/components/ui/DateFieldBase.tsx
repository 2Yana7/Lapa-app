import { useState } from "react";
import { DiaryDateField } from "@/components/health/DiaryDateField";
import { dayKey } from "@/lib/health-diary";

export type DateFieldProps = { label: string; value: string; onChange: (value: string) => void; maximumDate?: Date };

export function DateField({ label, value, onChange, maximumDate }: DateFieldProps) {
  const [open, setOpen] = useState(false);
  return <DiaryDateField label={label} value={value} today={dayKey(new Date())}
    latestDay={maximumDate ? dayKey(maximumDate) : undefined} open={open} disabled={false}
    onToggle={() => setOpen(!open)} onChange={(date) => { onChange(date); setOpen(false); }} />;
}
