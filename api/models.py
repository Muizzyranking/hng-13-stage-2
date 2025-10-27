import uuid

from django.db import models
from django.utils import timezone


class Country(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=255, unique=True)
    capital = models.CharField(max_length=255, null=True, blank=True)
    region = models.CharField(max_length=100, null=True, blank=True)
    population = models.BigIntegerField()
    currency_code = models.CharField(max_length=10, null=True, blank=True)
    exchange_rate = models.DecimalField(
        max_digits=15, decimal_places=6, null=True, blank=True
    )
    estimated_gdp = models.DecimalField(
        max_digits=20, decimal_places=2, null=True, blank=True
    )
    flag_url = models.URLField(max_length=500, null=True, blank=True)
    last_refreshed_at = models.DateTimeField(default=timezone.now)

    def __str__(self):
        return f"{self.name}"

    class Meta:
        db_table = "countries"
        ordering = ["name"]
        indexes = [
            models.Index(fields=["name"]),
            models.Index(fields=["region"]),
            models.Index(fields=["currency_code"]),
        ]


class SystemStatus(models.Model):
    last_refreshed_at = models.DateTimeField(default=timezone.now)
    total_countries = models.IntegerField(default=0)

    class Meta:
        db_table = "system_status"

    @classmethod
    def get_or_create_status(cls):
        status, created = cls.objects.get_or_create(pk=1)
        return status

    @classmethod
    def update_status(cls, total_countries):
        status = cls.get_or_create_status()
        status.total_countries = total_countries
        status.last_refreshed_at = timezone.now()
        status.save()
        return status
