from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("pets", "0004_pet_weight_goal")]

    operations = [
        migrations.AddField(
            model_name="pet",
            name="weight_goal_start_kg",
            field=models.DecimalField(blank=True, decimal_places=2, max_digits=6, null=True),
        ),
    ]
