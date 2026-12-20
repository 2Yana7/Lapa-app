from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("nutrition", "0008_label_read_cache"),
    ]

    operations = [
        migrations.AlterField(
            model_name="ingredient",
            name="predicted_category",
            field=models.CharField(
                choices=[
                    ("animal_protein", "Животный белок"),
                    ("plant_protein", "Растительный белок"),
                    ("grain", "Зерновой компонент"),
                    ("fat", "Жир"),
                    ("fiber", "Клетчатка"),
                    ("carbohydrate", "Углеводный компонент"),
                    ("vitamin_mineral", "Витаминно-минеральная добавка"),
                    ("additive", "Технологическая добавка"),
                    ("other", "Другое"),
                ],
                max_length=30,
            ),
        ),
    ]
