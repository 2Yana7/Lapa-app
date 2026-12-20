# создано средствами Django 5.2.7, дата: 2026-10-17 15:35

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('nutrition', '0003_food_dietary_profile_food_target_size'),
    ]

    operations = [
        migrations.AddField(
            model_name='food',
            name='additives_text',
            field=models.TextField(blank=True),
        ),
        migrations.AddField(
            model_name='food',
            name='declared_nutrients',
            field=models.JSONField(blank=True, default=dict),
        ),
        migrations.AlterField(
            model_name='food',
            name='dietary_profile',
            field=models.CharField(choices=[('standard', 'Стандартный рацион'), ('weight_control', 'Контроль веса'), ('hypoallergenic', 'Гипоаллергенный'), ('sensitive_digestion', 'Чувствительное пищеварение'), ('urinary', 'Поддержка мочевыделительной системы'), ('renal', 'Специализированный почечный рацион'), ('joint_support', 'Поддержка суставов и подвижности'), ('skin_coat', 'Поддержка кожи и шерсти'), ('hairball', 'Контроль образования комков шерсти'), ('dental', 'Поддержка здоровья полости рта'), ('cardiac', 'Поддержка сердечно-сосудистой системы'), ('diabetic', 'Контроль уровня глюкозы'), ('hepatic', 'Поддержка функции печени')], default='standard', max_length=30),
        ),
    ]
