import { File } from "expo-file-system";

import type { LabelPhoto } from "@/lib/label-photos";

// телефон: в Expo SDK 57 глобальный fetch — это expo/fetch, а он НЕ понимает
// старый формат React Native { uri, name, type } в FormData: бросает
// «unsupported FormDataPart» ещё до отправки, и это выглядело как «нет связи»
// file из expo-file-system реализует Blob и отдаёт байты, это expo/fetch умеет
// веб-версия — label-form.web.ts
export async function buildLabelForm(photos: LabelPhoto[]): Promise<FormData> {
  const form = new FormData();
  for (const photo of photos) {
    form.append("images", new File(photo.uri) as unknown as Blob);
  }
  return form;
}
