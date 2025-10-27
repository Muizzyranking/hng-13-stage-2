from ninja import NinjaAPI, Query
from django.http import FileResponse, JsonResponse
from typing import List, Optional
from .models import Country, SystemStatus
from .schemas import CountrySchema, StatusSchema, ErrorSchema, MessageSchema
from .services import CountryService

api = NinjaAPI(title="Country Currency & Exchange API")


@api.exception_handler(Exception)
def custom_exception_handler(request, exc):
    if "Could not fetch data from" in str(exc):
        return JsonResponse(
            {"error": "External data source unavailable", "details": str(exc)},
            status=503,
        )
    return JsonResponse(
        {"error": "Internal server error", "details": str(exc)}, status=500
    )


@api.post("/countries/refresh", response={200: MessageSchema, 503: ErrorSchema})
def refresh_countries(request):
    """Fetch all countries and exchange rates, then cache them in the database"""
    try:
        processed_count = CountryService.refresh_countries()
        return 200, {
            "message": "Countries data refreshed successfully",
            "countries_processed": processed_count,
        }
    except Exception as e:
        if "Could not fetch data from" in str(e):
            return 503, {
                "error": "External data source unavailable",
                "details": str(e),
            }
        raise


@api.get("/countries", response=List[CountrySchema])
def list_countries(
    request,
    region: Optional[str] = Query(None),
    currency: Optional[str] = Query(None),
    sort: Optional[str] = Query(None),
):
    """Get all countries from the DB with optional filters and sorting"""
    queryset = Country.objects.all()

    if region:
        queryset = queryset.filter(region__iexact=region)

    if currency:
        queryset = queryset.filter(currency_code__iexact=currency)

    if sort:
        if sort == "gdp_desc":
            queryset = queryset.order_by("-estimated_gdp")
        elif sort == "gdp_asc":
            queryset = queryset.order_by("estimated_gdp")
        elif sort == "population_desc":
            queryset = queryset.order_by("-population")
        elif sort == "population_asc":
            queryset = queryset.order_by("population")
        elif sort == "name_asc":
            queryset = queryset.order_by("name")
        elif sort == "name_desc":
            queryset = queryset.order_by("-name")

    return list(queryset)


@api.get("/countries/image", response={200: None, 404: ErrorSchema})
def get_summary_image(request):
    """Serve the generated summary image"""
    print("entered")
    image_path = CountryService.get_summary_image_path()

    if image_path:
        return FileResponse(open(image_path, "rb"), content_type="image/png")

    return 404, {"error": "Summary image not found"}


@api.get("/countries/{name}", response={200: CountrySchema, 404: ErrorSchema})
def get_country(request, name: str):
    """Get one country by name"""
    try:
        country = Country.objects.get(name__iexact=name)
        return 200, country
    except Country.DoesNotExist:
        return 404, {"error": "Country not found"}


@api.delete("/countries/{name}", response={200: MessageSchema, 404: ErrorSchema})
def delete_country(request, name: str):
    """Delete a country record"""
    try:
        country = Country.objects.get(name__iexact=name)
        country_name = country.name
        country.delete()

        # Update system status
        total_countries = Country.objects.count()
        SystemStatus.update_status(total_countries)

        return 200, {
            "message": f"Country '{country_name}' deleted successfully",
            "countries_processed": 1,
        }
    except Country.DoesNotExist:
        return 404, {"error": "Country not found"}


@api.get("/status", response=StatusSchema)
def get_status(request):
    """Show total countries and last refresh timestamp"""
    status = SystemStatus.get_or_create_status()
    return {
        "total_countries": status.total_countries,
        "last_refreshed_at": status.last_refreshed_at,
    }
