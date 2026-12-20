# создано средствами Django 5.2.7, дата: 2026-10-17 13:43

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
    ]

    operations = [
        migrations.CreateModel(
            name='Food',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('name', models.CharField(max_length=200)),
                ('brand', models.CharField(blank=True, max_length=150)),
                ('target_species', models.CharField(choices=[('cat', 'Кошки'), ('dog', 'Собаки')], max_length=10)),
                ('composition_text', models.TextField()),
                ('energy_kcal_per_100g', models.DecimalField(blank=True, decimal_places=2, max_digits=7, null=True)),
            ],
            options={
                'abstract': False,
            },
        ),
        migrations.CreateModel(
            name='Ingredient',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
                ('raw_name', models.CharField(max_length=250)),
                ('normalized_name', models.CharField(max_length=250)),
                ('position', models.PositiveIntegerField()),
                ('predicted_category', models.CharField(choices=[('animal_protein', 'Животный белок'), ('plant_protein', 'Растительный белок'), ('grain', 'Зерновой компонент'), ('fat', 'Жир'), ('fiber', 'Клетчатка'), ('vitamin_mineral', 'Витаминно-минеральная добавка'), ('additive', 'Технологическая добавка'), ('other', 'Другое')], max_length=30)),
                ('confidence', models.FloatField(blank=True, null=True)),
                ('model_version', models.CharField(blank=True, max_length=100)),
                ('food', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='ingredients', to='nutrition.food')),
            ],
            options={
                'ordering': ['position'],
                'constraints': [models.UniqueConstraint(fields=('food', 'position'), name='unique_food_position')],
            },
        ),
    ]
