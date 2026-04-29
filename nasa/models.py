from django.db import models


class NasaPictureOfTheDay(models.Model):
    MEDIA_IMAGE = 'image'
    MEDIA_VIDEO = 'video'

    title = models.CharField(max_length=255)
    date = models.DateField(unique=True)
    explanation = models.TextField()
    media_type = models.CharField(max_length=10, default=MEDIA_IMAGE)
    image_url = models.URLField(max_length=500, blank=True)
    hd_image_url = models.URLField(max_length=500, blank=True)

    def __str__(self):
        return f"{self.date} - {self.title}"