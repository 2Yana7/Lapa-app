import io
from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image
from rest_framework.test import APITestCase

from .models import Pet, WeightRecord


class PetApiTests(APITestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user("owner", password="safe-pass-123")
        self.other_user = get_user_model().objects.create_user("other", password="safe-pass-123")
        self.client.force_authenticate(self.user)

    def test_weight_goal_is_validated_saved_per_pet_and_can_be_cleared(self):
        pet = Pet.objects.create(
            owner=self.user,
            name="Буся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 5, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg="4.10",
        )
        url = f"/api/pets/{pet.id}/weight-goal/"
        payload = {"weight_goal_min_kg": "4.20", "weight_goal_max_kg": "4.50"}
        self.assertEqual(self.client.put(url, {**payload, "weight_goal_min_kg": "5.00"}, format="json").status_code, 400)
        self.assertEqual(self.client.put(url, {**payload, "weight_goal_max_kg": None}, format="json").status_code, 400)
        self.assertEqual(self.client.put(url, payload, format="json").status_code, 200)

        profile = self.client.get(f"/api/pets/{pet.id}/")
        self.assertEqual(profile.data["weight_goal_min_kg"], "4.20")
        self.assertEqual(profile.data["weight_goal_max_kg"], "4.50")
        self.assertEqual(profile.data["current_weight_kg"], "4.10")

        self.client.force_authenticate(self.other_user)
        self.assertEqual(self.client.put(url, payload, format="json").status_code, 404)
        self.client.force_authenticate(self.user)
        cleared = self.client.put(url, dict.fromkeys(payload), format="json")
        self.assertEqual(cleared.status_code, 200)
        self.assertEqual(cleared.data, {**dict.fromkeys(payload), "weight_goal_start_kg": None})

    def test_profile_weight_and_measurements_stay_in_sync_with_a_fixed_goal_start(self):
        created = self.client.post("/api/pets/", {
            "name": "Буся",
            "species": "cat",
            "birth_date": "2021-05-01",
            "sex": "female",
            "current_weight_kg": "6.50",
        }, format="json")
        self.assertEqual(created.status_code, 201)
        pet_id = created.data["id"]
        profile_url = f"/api/pets/{pet_id}/"
        history_url = f"/api/weight-records/?pet={pet_id}"

        initial, = self.client.get(history_url).data
        self.assertTrue(initial["is_initial"])
        initial_url = f"/api/weight-records/{initial['id']}/"
        correction = self.client.patch(initial_url, {"weight_kg": "6.40"}, format="json")
        self.assertEqual(correction.status_code, 200)
        self.assertEqual(correction.data["measured_at"], initial["measured_at"])
        self.assertEqual(self.client.get(profile_url).data["current_weight_kg"], "6.40")

        updated = self.client.patch(profile_url, {"current_weight_kg": "6.00"}, format="json")
        self.assertEqual(updated.status_code, 200)
        self.assertEqual([row["weight_kg"] for row in self.client.get(history_url).data], ["6.00", "6.40"])
        self.client.patch(profile_url, {"current_weight_kg": "6"}, format="json")
        self.assertEqual(len(self.client.get(history_url).data), 2)

        goal_url = f"{profile_url}weight-goal/"
        target = {"weight_goal_min_kg": "4.00", "weight_goal_max_kg": "4.00"}
        goal = self.client.put(goal_url, target, format="json")
        self.assertEqual(goal.status_code, 200)
        self.assertEqual(goal.data["weight_goal_start_kg"], "6.00")
        now = timezone.now()
        for measured_at, weight, expected in [
            (now, "5.70", "5.70"),
            (now - timedelta(days=1), "6.20", "5.70"),
        ]:
            measured = self.client.post("/api/weight-records/", {
                "pet": pet_id, "measured_at": measured_at.isoformat(), "weight_kg": weight,
            }, format="json")
            self.assertEqual(measured.status_code, 201)
            self.assertEqual(self.client.get(profile_url).data["current_weight_kg"], expected)

        edited_goal = self.client.put(goal_url, {**target, "weight_goal_max_kg": "4.50"}, format="json")
        self.assertEqual(edited_goal.data["weight_goal_start_kg"], "6.00")
        correction = self.client.patch(initial_url, {"weight_kg": "6.30"}, format="json")
        self.assertEqual(correction.status_code, 200)
        self.assertEqual(self.client.get(profile_url).data["current_weight_kg"], "5.70")
        self.assertEqual(self.client.delete(initial_url).status_code, 400)

        latest = self.client.get(history_url).data[0]
        moved = self.client.patch(f"/api/weight-records/{latest['id']}/", {
            "measured_at": (now - timedelta(days=2)).isoformat(),
            "weight_kg": "5.80",
            "notes": "Исправлен замер за прошлую неделю",
        }, format="json")
        self.assertEqual(moved.status_code, 200)
        self.assertEqual(moved.data["id"], latest["id"])
        self.assertEqual(moved.data["notes"], "Исправлен замер за прошлую неделю")
        self.assertEqual(self.client.get(profile_url).data["current_weight_kg"], "6.00")

    def test_create_pet_assigns_current_owner(self):
        response = self.client.post(
            "/api/pets/",
            {
                "name": "Мурка",
                "species": "cat",
                "breed": "",
                "birth_date": "2022-04-10",
                "sex": "female",
                "current_weight_kg": "4.20",
                "activity_level": "normal",
                "is_neutered": True,
                "notes": "",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(Pet.objects.get().owner, self.user)

    def test_list_does_not_expose_another_users_pet(self):
        Pet.objects.create(
            owner=self.other_user,
            name="Чужой питомец",
            species=Pet.Species.DOG,
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg="12.00",
        )

        response = self.client.get("/api/pets/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, [])

    def test_create_and_update_pet_restrictions(self):
        payload = {
            "name": "Рэй",
            "species": "dog",
            "breed": "Лабрадор",
            "birth_date": "2020-04-10",
            "sex": "male",
            "current_weight_kg": "28.00",
            "activity_level": "normal",
            "is_neutered": False,
            "notes": "",
            "allergies_input": ["курица"],
            "conditions_input": ["лишний вес"],
        }

        created = self.client.post("/api/pets/", payload, format="json")

        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.data["allergies"][0]["name"], "курица")
        self.assertEqual(created.data["conditions"][0]["name"], "лишний вес")

        payload["allergies_input"] = ["говядина"]
        updated = self.client.put(
            f"/api/pets/{created.data['id']}/",
            payload,
            format="json",
        )

        self.assertEqual(updated.status_code, 200)
        self.assertEqual(updated.data["allergies"][0]["name"], "говядина")

    def test_upload_pet_avatar(self):
        pet = Pet.objects.create(
            owner=self.user,
            name="Буся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 5, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg="4.10",
        )
        buffer = io.BytesIO()
        Image.new("RGB", (32, 32), color="#DDEAF6").save(buffer, format="JPEG")
        photo = SimpleUploadedFile("busya.jpg", buffer.getvalue(), content_type="image/jpeg")

        response = self.client.post(f"/api/pets/{pet.id}/avatar/", {"avatar": photo}, format="multipart")

        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.data["avatar_url"].startswith("data:image/jpeg;base64,"))

    def test_weight_record_updates_current_weight_and_can_be_filtered(self):
        pet = Pet.objects.create(
            owner=self.user,
            name="Буся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 5, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg="4.10",
        )
        other_pet = Pet.objects.create(
            owner=self.user,
            name="Рэй",
            species=Pet.Species.DOG,
            birth_date=date(2020, 5, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg="20.00",
        )
        WeightRecord.objects.create(
            pet=other_pet,
            measured_at=timezone.now() - timedelta(days=1),
            weight_kg="20.50",
        )

        created = self.client.post(
            "/api/weight-records/",
            {
                "pet": pet.id,
                "measured_at": timezone.now().isoformat(),
                "weight_kg": "4.35",
                "notes": "Утреннее измерение",
            },
            format="json",
        )

        self.assertEqual(created.status_code, 201)
        pet.refresh_from_db()
        self.assertEqual(str(pet.current_weight_kg), "4.35")
        listed = self.client.get(f"/api/weight-records/?pet={pet.id}")
        self.assertEqual(listed.status_code, 200)
        self.assertEqual(len(listed.data), 1)
        self.assertEqual(listed.data[0]["pet"], pet.id)

    def test_weight_record_rejects_future_date_and_another_users_pet(self):
        own_pet = Pet.objects.create(
            owner=self.user,
            name="Буся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 5, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg="4.10",
        )
        foreign_pet = Pet.objects.create(
            owner=self.other_user,
            name="Чужой питомец",
            species=Pet.Species.DOG,
            birth_date=date(2020, 1, 1),
            sex=Pet.Sex.MALE,
            current_weight_kg="12.00",
        )

        future = self.client.post(
            "/api/weight-records/",
            {
                "pet": own_pet.id,
                "measured_at": (timezone.now() + timedelta(days=1)).isoformat(),
                "weight_kg": "4.20",
            },
            format="json",
        )
        foreign = self.client.post(
            "/api/weight-records/",
            {
                "pet": foreign_pet.id,
                "measured_at": timezone.now().isoformat(),
                "weight_kg": "12.20",
            },
            format="json",
        )

        self.assertEqual(future.status_code, 400)
        self.assertEqual(foreign.status_code, 400)

    def test_older_measurement_does_not_replace_current_weight_until_latest_is_deleted(self):
        pet = Pet.objects.create(
            owner=self.user,
            name="Буся",
            species=Pet.Species.CAT,
            birth_date=date(2021, 5, 1),
            sex=Pet.Sex.FEMALE,
            current_weight_kg="4.10",
        )
        now = timezone.now()
        latest = self.client.post(
            "/api/weight-records/",
            {"pet": pet.pk, "measured_at": now.isoformat(), "weight_kg": "4.35"},
            format="json",
        )
        earlier = self.client.post(
            "/api/weight-records/",
            {"pet": pet.pk, "measured_at": (now - timedelta(days=1)).isoformat(), "weight_kg": "4.20"},
            format="json",
        )
        self.assertEqual(latest.status_code, 201)
        self.assertEqual(earlier.status_code, 201)
        pet.refresh_from_db()
        self.assertEqual(str(pet.current_weight_kg), "4.35")

        deleted = self.client.delete(f"/api/weight-records/{latest.data['id']}/")
        self.assertEqual(deleted.status_code, 204)
        pet.refresh_from_db()
        self.assertEqual(str(pet.current_weight_kg), "4.20")


