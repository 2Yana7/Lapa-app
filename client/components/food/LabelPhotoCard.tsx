import { Camera, ImagePlus, ScanText, X } from "@/components/icons";
import { useState } from "react";
import { Image, Platform, Pressable, StyleSheet, View } from "react-native";

import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Notice } from "@/components/ui/Notice";
import { Caption, Emphasis } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { api } from "@/lib/api";
import { ApiError, errorMessage } from "@/lib/api-client";
import { recognizeOnDevice } from "@/lib/device-ocr";
import { buildLabelForm } from "@/lib/label-form";
import { MAX_LABEL_PHOTOS, pickLabelPhotos, takeLabelPhoto, type LabelPhoto } from "@/lib/label-photos";
import { useTheme } from "@/lib/theme";
import type { LabelDraft } from "@/lib/types";

// фото этикетки → нейросеть на сервере → черновик полей. Черновик всегда
// редактируемый: распознанное нужно проверить глазами перед анализом
export function LabelPhotoCard({ onRead }: { onRead: (draft: LabelDraft) => void }) {
  const theme = useTheme();
  const [photos, setPhotos] = useState<LabelPhoto[]>([]);
  const [reading, setReading] = useState(false);
  const [error, setError] = useState("");
  const room = MAX_LABEL_PHOTOS - photos.length;

  const add = async (source: "camera" | "library") => {
    setError("");
    try {
      if (source === "camera") {
        const photo = await takeLabelPhoto();
        if (photo) setPhotos((current) => [...current, photo].slice(0, MAX_LABEL_PHOTOS));
      } else {
        const picked = await pickLabelPhotos(room);
        setPhotos((current) => [...current, ...picked].slice(0, MAX_LABEL_PHOTOS));
      }
    } catch (pickError) {
      setError(errorMessage(pickError, "Не удалось получить фото"));
    }
  };

  const read = async () => {
    setError("");
    setReading(true);
    try {
      onRead(await readDraft(photos));
      setPhotos([]);
    } catch (readError) {
      setError(errorMessage(readError, "Не удалось прочитать этикетку"));
    } finally {
      setReading(false);
    }
  };

  return (
    <Card>
      <View style={styles.heading}>
        <View style={[styles.icon, { backgroundColor: theme.accentSoft }]}>
          <ScanText color={theme.accent} size={22} />
        </View>
        <View style={styles.headingText}>
          <Emphasis>Сфотографировать этикетку</Emphasis>
          <Caption>До {MAX_LABEL_PHOTOS} фото: состав, анализ и лицевая сторона упаковки.</Caption>
        </View>
      </View>

      {photos.length > 0 && (
        <View style={styles.thumbs}>
          {photos.map((photo, index) => (
            <View key={photo.uri}>
              <Image source={{ uri: photo.uri }} style={[styles.thumb, { borderColor: theme.separator }]} accessibilityLabel={`Фото ${index + 1}`} />
              <Pressable
                accessibilityRole="button"
                accessibilityLabel={`Убрать фото ${index + 1}`}
                onPress={() => setPhotos((current) => current.filter((p) => p.uri !== photo.uri))}
                style={[styles.remove, { backgroundColor: theme.text }]}
                hitSlop={8}
              >
                <X color={theme.background} size={14} />
              </Pressable>
            </View>
          ))}
        </View>
      )}

      {room > 0 && (
        <View style={styles.row}>
          {/* в браузере на компьютере камеры обычно нет — там выбор файла */}
          {Platform.OS !== "web" && <Button title="Камера" variant="secondary" icon={Camera} onPress={() => add("camera")} style={styles.flex} />}
          <Button title={Platform.OS === "web" ? "Выбрать фото" : "Галерея"} variant="secondary" icon={ImagePlus} onPress={() => add("library")} style={styles.flex} />
        </View>
      )}

      {photos.length > 0 && <Button title={reading ? "Читаем этикетку…" : "Распознать"} icon={ScanText} loading={reading} onPress={read} />}
      {error ? <Notice tone="error">{error}</Notice> : null}
    </Card>
  );
}

// порядок: ML Kit на телефоне (только латинские этикетки, сервер разбирает
// текст без нейросети) → фото на сервер: Tesseract, а если он занят, не
// уложился в несколько секунд или не справился — Haiku
async function readDraft(photos: LabelPhoto[]) {
  const deviceText = await recognizeOnDevice(photos.map((photo) => photo.uri));
  if (deviceText) {
    try {
      return await api.readLabelText(deviceText);
    } catch (error) {
      // 422 — текст не разобрался, отправляем само фото
      if (!(error instanceof ApiError && error.status === 422)) throw error;
    }
  }
  return api.readLabel(await buildLabelForm(photos));
}

const styles = StyleSheet.create({
  heading: { flexDirection: "row", gap: space.md, alignItems: "center" },
  icon: { width: 44, height: 44, borderRadius: radius.md, alignItems: "center", justifyContent: "center" },
  headingText: { flex: 1, gap: 2 },
  thumbs: { flexDirection: "row", gap: space.md, flexWrap: "wrap" },
  thumb: { width: 88, height: 88, borderRadius: radius.md, borderWidth: 1 },
  remove: { position: "absolute", top: -6, right: -6, width: 24, height: 24, borderRadius: 12, alignItems: "center", justifyContent: "center" },
  row: { flexDirection: "row", gap: space.md },
  flex: { flex: 1 },
});
