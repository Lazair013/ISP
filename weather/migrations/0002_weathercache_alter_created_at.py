import django.utils.timezone
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('weather', '0001_initial'),
    ]

    operations = [
        migrations.AlterField(
            model_name='weathercache',
            name='created_at',
            field=models.DateTimeField(default=django.utils.timezone.now),
        ),
    ]
