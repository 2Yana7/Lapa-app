import textRecognition from "../modules/petcare-text-recognition/src/PetcareTextRecognitionModule";

// библиотека ML Kit читает только латиницу: русскую этикетку он превращает в набор
// похожих латинских букв («COCTAB»). Поэтому текст отдаём серверу, только
// если в нём есть английские разделы этикетки, — иначе фото уходит целиком
// в Tesseract (rus+eng) на сервере
const LABEL_KEYWORDS = /(composition|ingredients|analytical constituents|guaranteed analysis|crude protein|protein|fat content|crude fib|moisture|crude ash)/gi;

export async function recognizeOnDevice(uris: string[]): Promise<string | null> {
  if (!textRecognition) return null;
  let timer: ReturnType<typeof setTimeout> | undefined;
  try {
    const module = textRecognition;
    const deadline = Date.now() + 2500;
    const recognition = (async () => {
      const texts = [];
      for (const uri of uris) {
        if (Date.now() >= deadline) return null;
        texts.push(await module.recognizeText(uri));
      }
      return texts.join("\n");
    })();
    // нативное распознавание не должно задержать отправку на сервер
    const text = await Promise.race([
      recognition,
      new Promise<null>((resolve) => { timer = setTimeout(() => resolve(null), 2500); }),
    ]);
    if (!text || /[А-Яа-яЁё]/.test(text)) return null;
    const keywords = new Set((text.match(LABEL_KEYWORDS) ?? []).map((word) => word.toLowerCase()));
    return keywords.size >= 2 ? text : null;
  } catch (error) {
    console.warn("[ocr] ML Kit не сработал:", error);
    return null;
  } finally {
    clearTimeout(timer);
  }
}
