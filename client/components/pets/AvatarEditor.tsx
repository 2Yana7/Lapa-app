import { RotateCcw, RotateCw, ZoomIn, ZoomOut } from "@/components/icons";
import { Button } from "@/components/ui/Button";
import { Notice } from "@/components/ui/Notice";
import { Body, Caption, Emphasis } from "@/components/ui/Text";
import { radius, space } from "@/constants/tokens";
import { editPetAvatar, type PetAvatarUpload } from "@/lib/pet-avatar";
import { useTheme } from "@/lib/theme";
import { useState } from "react";
import { ActivityIndicator, Image, Modal, Pressable, StyleSheet, View } from "react-native";

type Props = {
  avatar: PetAvatarUpload;
  onCancel: () => void;
  onConfirm: (avatar: PetAvatarUpload) => void;
};

export function AvatarEditor({ avatar, onCancel, onConfirm }: Props) {
  const theme = useTheme();
  const [rotation, setRotation] = useState(0);
  const [zoom, setZoom] = useState(1);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  const changeZoom = (delta: number) => {
    setZoom((current) => Math.min(2.5, Math.max(1, Math.round((current + delta) * 10) / 10)));
  };

  const apply = async () => {
    setSaving(true);
    setError("");
    try {
      onConfirm(await editPetAvatar(avatar, rotation, zoom));
    } catch {
      setError("Не удалось обработать фотографию. Попробуйте другой файл.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Modal transparent animationType="fade" onRequestClose={onCancel}>
      <View style={[styles.scrim, { backgroundColor: theme.scrim }]}>
        <View style={[styles.dialog, { backgroundColor: theme.card }] }>
          <View style={styles.heading}>
            <Emphasis>Настройте фотографию</Emphasis>
            <Caption>Питомец будет виден внутри круглой области.</Caption>
          </View>

          <View style={[styles.viewport, { backgroundColor: theme.cardMuted }] }>
            <Image
              source={{ uri: avatar.uri }}
              resizeMode="cover"
              style={[styles.preview, { transform: [{ rotate: `${rotation}deg` }, { scale: zoom }] }]}
            />
          </View>

          <View style={styles.controls}>
            <Control icon={RotateCcw} label="Повернуть влево" onPress={() => setRotation((value) => value - 90)} />
            <Control icon={ZoomOut} label="Отдалить" disabled={zoom <= 1} onPress={() => changeZoom(-0.1)} />
            <View style={[styles.zoomValue, { backgroundColor: theme.cardMuted }]}>
              <Body>{zoom.toFixed(1)}×</Body>
            </View>
            <Control icon={ZoomIn} label="Приблизить" disabled={zoom >= 2.5} onPress={() => changeZoom(0.1)} />
            <Control icon={RotateCw} label="Повернуть вправо" onPress={() => setRotation((value) => value + 90)} />
          </View>

          <View style={styles.actions}>
            <Button title="Отмена" variant="plain" onPress={onCancel} style={styles.action} />
            <Button title="Использовать фото" loading={saving} onPress={apply} style={styles.action} />
          </View>
          {error ? <Notice tone="error">{error}</Notice> : null}
          {saving ? <ActivityIndicator color={theme.tint} /> : null}
        </View>
      </View>
    </Modal>
  );
}

function Control({ icon: Icon, label, disabled, onPress }: { icon: typeof RotateCcw; label: string; disabled?: boolean; onPress: () => void }) {
  const theme = useTheme();
  return (
    <Pressable accessibilityRole="button" accessibilityLabel={label} disabled={disabled} onPress={onPress} style={({ pressed }) => [styles.control, { backgroundColor: theme.accentSoft }, pressed && styles.pressed, disabled && styles.disabled]}>
      <Icon color={theme.text} size={20} />
    </Pressable>
  );
}

const styles = StyleSheet.create({
  scrim: { flex: 1, padding: space.xl, alignItems: "center", justifyContent: "center" },
  dialog: { width: "100%", maxWidth: 560, borderRadius: 30, padding: space.xxl, gap: space.xl },
  heading: { gap: space.xs },
  viewport: { width: 300, height: 300, maxWidth: "100%", alignSelf: "center", borderRadius: 150, overflow: "hidden" },
  preview: { width: "100%", height: "100%" },
  controls: { flexDirection: "row", alignItems: "center", justifyContent: "center", gap: space.sm },
  control: { width: 44, height: 44, borderRadius: 22, alignItems: "center", justifyContent: "center" },
  zoomValue: { minWidth: 58, height: 44, borderRadius: radius.pill, alignItems: "center", justifyContent: "center" },
  actions: { flexDirection: "row", gap: space.sm },
  action: { flex: 1 },
  pressed: { opacity: 0.72 },
  disabled: { opacity: 0.35 },
});
