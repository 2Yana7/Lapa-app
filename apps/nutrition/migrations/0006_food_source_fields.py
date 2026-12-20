from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("nutrition", "0005_food_feeding_purpose_food_food_form"),
    ]

    operations = [
        migrations.AddField(
            model_name="food",
            name="source_url",
            field=models.URLField(blank=True, max_length=1000),
        ),
        migrations.AddField(
            model_name="food",
            name="source_title",
            field=models.CharField(blank=True, max_length=300),
        ),
        migrations.AddField(
            model_name="food",
            name="source_retrieved_at",
            field=models.DateTimeField(blank=True, null=True),
        ),
    ]
