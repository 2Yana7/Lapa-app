// распознавание текста на устройстве есть только на Android (ML Kit) —
// device-ocr.android.ts. В вебе и на iOS фото сразу уходит на сервер
export async function recognizeOnDevice(_uris: string[]): Promise<string | null> {
  return null;
}
