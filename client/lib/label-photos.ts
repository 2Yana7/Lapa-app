import { ImageManipulator, SaveFormat } from "expo-image-manipulator";
import * as ImagePicker from "expo-image-picker";
import { Platform } from "react-native";

// фото этикетки сжимаем на устройстве: ~1600 px по длинной стороне хватает,
// чтобы прочитать мелкий шрифт, а запрос к нейросети и трафик в разы меньше
const MAX_SIDE = 1600;
export const MAX_LABEL_PHOTOS = 3;

export type LabelPhoto = { uri: string; width: number; height: number };

export async function takeLabelPhoto(): Promise<LabelPhoto | null> {
  if (Platform.OS !== "web") {
    const permission = await ImagePicker.requestCameraPermissionsAsync();
    if (!permission.granted) throw new Error("Нет доступа к камере. Разрешите его в настройках телефона.");
  }
  const result = await ImagePicker.launchCameraAsync({ mediaTypes: ["images"], quality: 1 });
  if (result.canceled || !result.assets[0]) return null;
  return compress(result.assets[0]);
}

export async function pickLabelPhotos(limit: number): Promise<LabelPhoto[]> {
  const result = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ["images"],
    allowsMultipleSelection: true,
    selectionLimit: limit,
    quality: 1,
  });
  if (result.canceled) return [];
  return Promise.all(result.assets.slice(0, limit).map(compress));
}

async function compress(asset: ImagePicker.ImagePickerAsset): Promise<LabelPhoto> {
  const context = ImageManipulator.manipulate(asset.uri);
  if (Math.max(asset.width, asset.height) > MAX_SIDE) {
    context.resize(asset.width >= asset.height ? { width: MAX_SIDE } : { height: MAX_SIDE });
  }
  const image = await context.renderAsync();
  const saved = await image.saveAsync({ compress: 0.8, format: SaveFormat.JPEG });
  return { uri: saved.uri, width: saved.width, height: saved.height };
}
