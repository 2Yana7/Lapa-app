from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("nutrition", "0004_food_additives_text_food_declared_nutrients_and_more"),
    ]

    operations = [
        migrations.AddField(
            model_name="food",
            name="feeding_purpose",
            field=models.CharField(
                choices=[
                    ("unknown", "Не указано"),
                    ("complete", "Полнорационный корм"),
                    ("complementary", "Дополнительный корм"),
                    ("treat", "Лакомство"),
                ],
                default="unknown",
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name="food",
            name="food_form",
            field=models.CharField(
                choices=[
                    ("unknown", "Не указано"),
                    ("dry", "Сухой"),
                    ("wet", "Влажный"),
                ],
                default="unknown",
                max_length=10,
            ),
        ),
    ]
