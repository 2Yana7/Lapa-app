import { useLocalSearchParams, useRouter } from "expo-router";
import { observer } from "mobx-react-lite";

import { draftFromPet, PetForm } from "@/components/pets/PetForm";
import { Notice } from "@/components/ui/Notice";
import { Screen } from "@/components/ui/Screen";
import { petsStore } from "@/lib/stores/rootStore";
import { showToast } from "@/lib/toast";

export default observer(function EditPetScreen() {
  const router = useRouter();
  const { id } = useLocalSearchParams<{ id: string }>();
  const pet = petsStore.byId(Number(id));

  if (!pet) {
    return (
      <Screen maxWidth={760}>
        <Notice tone="error">Питомец не найден.</Notice>
      </Screen>
    );
  }

  return (
    <Screen maxWidth={760}>
      <PetForm
        initial={draftFromPet(pet)}
        initialAvatarUrl={pet.avatar_url}
        submitLabel="Сохранить"
        onSubmit={async (draft, avatar) => {
          await petsStore.save(draft, pet.id);
          if (avatar) await petsStore.uploadAvatar(pet.id, avatar);
          showToast("Изменения сохранены");
          router.back();
        }}
      />
    </Screen>
  );
});
