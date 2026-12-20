import { TextField } from "@/components/ui/TextField";

export type ColorProps = { value: string; onChange: (value: string) => void; disabled: boolean };

export function DiaryCustomColor({ value, onChange, disabled }: ColorProps) {
  return <TextField label="Свой цвет (необязательно)" placeholder="#8064B2" value={value}
    onChangeText={onChange} maxLength={7} editable={!disabled} autoCapitalize="none" style={{ maxWidth: 220 }} />;
}
