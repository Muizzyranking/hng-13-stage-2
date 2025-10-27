import os
import random
from decimal import Decimal

import requests
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from PIL import Image, ImageDraw, ImageFont

from .models import Country, SystemStatus


class CountryService:
    COUNTRIES_API = "https://restcountries.com/v2/all?fields=name,capital,region,population,flag,currencies"
    CURRENCY_API = "https://open.er-api.com/v6/latest/USD"

    @staticmethod
    def requests(api, timeout=10):
        try:
            response = requests.get(api, timeout=timeout)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as e:
            raise Exception(f"API request failed: {str(e)}")

    @classmethod
    def fetch_countries_data(cls):
        try:
            return cls.requests(cls.COUNTRIES_API)
        except Exception as e:
            raise Exception(f"Could not fetch data from Countries API: {str(e)}")

    @classmethod
    def fetch_exchange_rates(cls):
        try:
            return cls.requests(cls.CURRENCY_API)
        except Exception as e:
            raise Exception(f"Could not fetch data from Currency API: {str(e)}")

    @staticmethod
    def calculated_estimated_gdp(population, exchange_rate):
        """
        estimated_gdp — computed from population × random(1000–2000) ÷ exchange_rate
        """
        try:
            if exchange_rate is None or exchange_rate <= 0:
                return None
            multiplier = random.randint(1000, 2000)
            estimated_gdp = (population * multiplier) / exchange_rate
            return Decimal(estimated_gdp)
        except Exception as e:
            raise Exception(f"Could not calculate estimated GDP: {str(e)}")

    @classmethod
    @transaction.atomic
    def refresh_countries(cls):
        countries_data = cls.fetch_countries_data()
        exchange_rates_data = cls.fetch_exchange_rates()

        processed = 0
        current_time = timezone.now()

        if "rates" not in exchange_rates_data:
            print(exchange_rates_data)
            raise Exception("Invalid exchange rates data received")

        exchange_rates = exchange_rates_data["rates"]

        for country_data in countries_data:
            name = country_data.get("name")
            if not name:
                continue
            capital = country_data.get("capital")
            region = country_data.get("region")
            population = country_data.get("population", 0)
            flag_url = country_data.get("flag")

            currencies = country_data.get("currencies", [])
            currency_code = None
            exchange_rate = None
            estimated_gdp = None

            if currencies and len(currencies) > 0:
                currency_code = currencies[0].get("code")

                if currency_code and currency_code in exchange_rates:
                    exchange_rate = Decimal(str(exchange_rates[currency_code]))
                    estimated_gdp = cls.calculated_estimated_gdp(
                        population, exchange_rate
                    )
            else:
                estimated_gdp = Decimal("0")

            Country.objects.update_or_create(
                name__iexact=name,
                defaults={
                    "name": name,
                    "capital": capital,
                    "region": region,
                    "population": population,
                    "currency_code": currency_code,
                    "exchange_rate": exchange_rate,
                    "estimated_gdp": estimated_gdp,
                    "flag_url": flag_url,
                    "last_refreshed_at": current_time,
                },
            )
            processed += 1

        total_countries = Country.objects.count()
        SystemStatus.update_status(total_countries)

        cls.generate_summary_image()
        return processed

    @classmethod
    def generate_summary_image(cls):
        """Generate summary image with country statistics"""
        total_countries = Country.objects.count()
        top_countries = Country.objects.filter(estimated_gdp__isnull=False).order_by(
            "-estimated_gdp"
        )[:5]

        status = SystemStatus.get_or_create_status()
        last_refresh = status.last_refreshed_at.strftime("%Y-%m-%d %H:%M:%S UTC")

        width, height = 800, 600
        img = Image.new("RGB", (width, height), color="#f0f4f8")
        draw = ImageDraw.Draw(img)

        try:
            title_font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 32
            )
            header_font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20
            )
            text_font = ImageFont.truetype(
                "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 16
            )
        except Exception:
            title_font = ImageFont.load_default()
            header_font = ImageFont.load_default()
            text_font = ImageFont.load_default()

        # Draw content
        y_offset = 30

        # Title
        draw.text(
            (50, y_offset), "Country Data Summary", fill="#1a202c", font=title_font
        )
        y_offset += 60

        # Total countries
        draw.text(
            (50, y_offset),
            f"Total Countries: {total_countries}",
            fill="#2d3748",
            font=header_font,
        )
        y_offset += 50

        # Top 5 countries
        draw.text(
            (50, y_offset),
            "Top 5 Countries by Estimated GDP:",
            fill="#2d3748",
            font=header_font,
        )
        y_offset += 40

        for i, country in enumerate(top_countries, 1):
            gdp_text = f"{i}. {country.name}: ${country.estimated_gdp:,.2f}"
            draw.text((70, y_offset), gdp_text, fill="#4a5568", font=text_font)
            y_offset += 30

        # Last refresh
        y_offset += 30
        draw.text(
            (50, y_offset),
            f"Last Refreshed: {last_refresh}",
            fill="#718096",
            font=text_font,
        )

        cache_dir = os.path.join(settings.BASE_DIR, "cache")
        os.makedirs(cache_dir, exist_ok=True)
        image_path = os.path.join(cache_dir, "summary.png")
        img.save(image_path)

    @staticmethod
    def get_summary_image_path():
        """Get path to summary image"""
        image_path = os.path.join(settings.BASE_DIR, "cache", "summary.png")
        print(image_path)
        return image_path if os.path.exists(image_path) else None
