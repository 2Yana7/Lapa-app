from django.contrib.auth import get_user_model
from rest_framework.test import APITestCase
from .models import Food


class FavoriteFoodTests(APITestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user("favorite-owner")
        self.other = get_user_model().objects.create_user("favorite-other")
        self.food = Food.objects.create(owner=self.owner, name="Корм", target_species="cat", composition_text="мясо", feeding_purpose="complete")
        Food.objects.create(owner=self.other, name="Чужой корм", target_species="cat", composition_text="мясо", is_favorite=True)
        self.client.force_authenticate(self.owner)

    def test_new_food_is_not_a_favorite_and_collection_is_owner_scoped(self):
        self.assertEqual(self.client.get("/api/foods/?favorites=1").data, [])
        self.assertEqual(len(self.client.get("/api/foods/").data), 1)

    def test_favorite_can_be_added_idempotently_and_removed_without_deleting_food(self):
        url = f"/api/foods/{self.food.pk}/favorite/"
        for _ in range(2):
            result = self.client.put(url, {"is_favorite": True}, format="json")
            self.assertEqual(result.status_code, 200)
            self.assertTrue(result.data["is_favorite"])
        self.assertEqual([food["id"] for food in self.client.get("/api/foods/?favorites=1").data], [self.food.pk])
        result = self.client.put(url, {"is_favorite": False}, format="json")
        self.assertEqual(result.status_code, 200)
        self.assertEqual(self.client.get("/api/foods/?favorites=1").data, [])
        self.assertTrue(Food.objects.filter(pk=self.food.pk).exists())

    def test_other_owner_cannot_change_favorite_and_missing_value_is_rejected(self):
        url = f"/api/foods/{self.food.pk}/favorite/"
        self.assertEqual(self.client.put(url, {}, format="json").status_code, 400)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.put(url, {"is_favorite": True}, format="json").status_code, 404)
        self.food.refresh_from_db()
        self.assertFalse(self.food.is_favorite)
