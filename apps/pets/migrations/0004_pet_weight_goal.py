from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pets", "0003_pet_avatar")]

    operations = [
        migrations.AddField(
            model_name="pet",
            name=name,
            field=models.DecimalField(max_digits=6, decimal_places=2, null=True, blank=True),
        )
        for name in ("weight_goal_min_kg", "weight_goal_max_kg")
    ]
