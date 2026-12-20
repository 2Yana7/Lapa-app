import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("nutrition", "0009_ingredient_carbohydrate_category"), ("pets", "0001_initial")]
    operations = [migrations.CreateModel(name="FeedingPlan", fields=[
        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
        ("created_at", models.DateTimeField(auto_now_add=True)),
        ("updated_at", models.DateTimeField(auto_now=True)),
        ("items", models.JSONField(default=list)),
        ("feeding_times", models.JSONField(default=list)),
        ("reminders_enabled", models.BooleanField(default=False)),
        ("pet", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name="feeding_plan", to="pets.pet")),
    ])]
