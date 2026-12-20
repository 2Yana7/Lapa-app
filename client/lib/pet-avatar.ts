import * as ImagePicker from "expo-image-picker";
import { manipulateAsync, SaveFormat } from "expo-image-manipulator";
import { Platform } from "react-native";

export type PetAvatarUpload = {
  uri: string;
  fileName: string;
  mimeType: string;
  width: number;
  height: number;
  file?: File;
};

export async function pickPetAvatar(): Promise<PetAvatarUpload | null> {
  const result = await ImagePicker.launchImageLibraryAsync({
    mediaTypes: ["images"],
    allowsEditing: false,
    quality: 0.82,
  });

  if (result.canceled || !result.assets[0]) return null;

  const asset = result.assets[0];
  if (asset.fileSize && asset.fileSize > 20 * 1024 * 1024) {
    throw new Error("Выберите фотографию размером не более 20 МБ.");
  }

  return {
    uri: asset.uri,
    fileName: asset.fileName || "pet-avatar.jpg",
    mimeType: asset.mimeType || "image/jpeg",
    width: asset.width,
    height: asset.height,
    file: asset.file,
  };
}

export async function editPetAvatar(avatar: PetAvatarUpload, rotation: number, zoom: number): Promise<PetAvatarUpload> {
  const normalizedRotation = ((rotation % 360) + 360) % 360;
  const rotatedWidth = normalizedRotation === 90 || normalizedRotation === 270 ? avatar.height : avatar.width;
  const rotatedHeight = normalizedRotation === 90 || normalizedRotation === 270 ? avatar.width : avatar.height;
  const cropSize = Math.max(1, Math.floor(Math.min(rotatedWidth, rotatedHeight) / zoom));
  const edited = await manipulateAsync(
    avatar.uri,
    [
      ...(normalizedRotation ? [{ rotate: normalizedRotation }] : []),
      {
        crop: {
          originX: Math.max(0, Math.floor((rotatedWidth - cropSize) / 2)),
          originY: Math.max(0, Math.floor((rotatedHeight - cropSize) / 2)),
          width: cropSize,
          height: cropSize,
        },
      },
      { resize: { width: 720, height: 720 } },
    ],
    { compress: 0.84, format: SaveFormat.JPEG },
  );

  return {
    uri: edited.uri,
    fileName: "pet-avatar.jpg",
    mimeType: "image/jpeg",
    width: edited.width,
    height: edited.height,
  };
}

export async function avatarFormData(avatar: PetAvatarUpload) {
  const form = new FormData();

  if (Platform.OS === "web" && avatar.file) {
    form.append("avatar", avatar.file, avatar.fileName);
  } else if (Platform.OS === "web") {
    const blob = await (await fetch(avatar.uri)).blob();
    form.append("avatar", blob, avatar.fileName);
  } else {
    form.append("avatar", {
      uri: avatar.uri,
      name: avatar.fileName,
      type: avatar.mimeType,
    } as unknown as Blob);
  }

  return form;
}
