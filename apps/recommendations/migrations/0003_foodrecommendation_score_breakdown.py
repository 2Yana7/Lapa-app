from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("recommendations", "0002_foodrecommendation_usage_guidance"),
    ]

    operations = [
        migrations.AddField(
            model_name="foodrecommendation",
            name="score_breakdown",
            field=models.JSONField(default=list),
        ),
    ]
