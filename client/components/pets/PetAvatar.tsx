import { Image, StyleSheet, View } from "react-native";

import { Body } from "@/components/ui/Text";
import { useTheme } from "@/lib/theme";
import type { Pet } from "@/lib/types";

type Props = {
  uri?: string | null;
  species: Pet["species"];
  size: number;
};

export function PetAvatar({ uri, species, size }: Props) {
  const theme = useTheme();
  const radius = size / 2;

  if (uri) {
    return <Image source={{ uri }} resizeMode="cover" style={{ width: size, height: size, borderRadius: radius }} />;
  }

  return (
    <View
      style={[
        styles.fallback,
        {
          width: size,
          height: size,
          borderRadius: radius,
          backgroundColor: species === "cat" ? theme.accentSoft : theme.positiveSoft,
        },
      ]}
    >
      <Body style={{ fontSize: size * 0.46, lineHeight: size * 0.56 }}>{species === "cat" ? "🐈" : "🐕"}</Body>
    </View>
  );
}

const styles = StyleSheet.create({
  fallback: { alignItems: "center", justifyContent: "center", overflow: "hidden" },
});
