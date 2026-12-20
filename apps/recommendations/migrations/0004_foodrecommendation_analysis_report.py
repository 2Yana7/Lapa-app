from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("recommendations", "0003_foodrecommendation_score_breakdown"),
    ]

    operations = [
        migrations.AddField(
            model_name="foodrecommendation",
            name="analysis_report",
            field=models.JSONField(default=dict),
        ),
    ]
