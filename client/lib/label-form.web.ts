import type { LabelPhoto } from "@/lib/label-photos";

// браузер: uri фото — blob:/data:, FormData нужен настоящий File
export async function buildLabelForm(photos: LabelPhoto[]): Promise<FormData> {
  const form = new FormData();
  for (const [index, photo] of photos.entries()) {
    const blob = await (await fetch(photo.uri)).blob();
    form.append("images", new File([blob], `label-${index + 1}.jpg`, { type: "image/jpeg" }));
  }
  return form;
}
