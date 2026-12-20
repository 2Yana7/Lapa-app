# создано средствами Django 5.2.7, дата: 2026-10-17 15:18

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('nutrition', '0002_food_is_for_neutered_food_life_stage_food_owner'),
    ]

    operations = [
        migrations.AddField(
            model_name='food',
            name='dietary_profile',
            field=models.CharField(choices=[('standard', 'Стандартный рацион'), ('weight_control', 'Контроль веса'), ('hypoallergenic', 'Гипоаллергенный'), ('sensitive_digestion', 'Чувствительное пищеварение'), ('urinary', 'Поддержка мочевыделительной системы'), ('renal', 'Специализированный почечный рацион')], default='standard', max_length=30),
        ),
        migrations.AddField(
            model_name='food',
            name='target_size',
            field=models.CharField(choices=[('any', 'Любой размер'), ('small', 'Мелкие породы'), ('medium', 'Средние породы'), ('large', 'Крупные породы')], default='any', max_length=10),
        ),
    ]
