import { useRouter } from "expo-router";

import { emptyPet, PetForm } from "@/components/pets/PetForm";
import { Screen } from "@/components/ui/Screen";
import { petsStore } from "@/lib/stores/rootStore";
import { showToast } from "@/lib/toast";

export default function NewPetScreen() {
  const router = useRouter();

  return (
    <Screen maxWidth={760}>
      <PetForm
        initial={emptyPet}
        submitLabel="Добавить питомца"
        onSubmit={async (draft, avatar) => {
          let pet = await petsStore.save(draft);
          if (avatar) pet = await petsStore.uploadAvatar(pet.id, avatar);
          showToast(`${pet.name} в списке`);
          router.replace({ pathname: "/pet/[id]", params: { id: String(pet.id) } });
        }}
      />
    </Screen>
  );
}
