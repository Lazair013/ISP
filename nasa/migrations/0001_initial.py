from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name='NasaPictureOfTheDay',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('title', models.CharField(max_length=255)),
                ('date', models.DateField(unique=True)),
                ('explanation', models.TextField()),
                ('image_url', models.URLField(max_length=500)),
                ('hd_image_url', models.URLField(blank=True, max_length=500)),
                ('media_type', models.CharField(max_length=50)),
                ('copyright', models.CharField(blank=True, max_length=255)),
                ('service_version', models.CharField(blank=True, max_length=20)),
                ('created_at', models.DateTimeField(auto_now_add=True)),
                ('updated_at', models.DateTimeField(auto_now=True)),
            ],
        ),
    ]
