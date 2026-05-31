from datetime import date
from typing import Any
from pydantic import BaseModel, Field


class Port(BaseModel):
    code: str
    name: str
    country: str
    region: str
    description: str = ""
    image_url: str = ""
    lat: float | None = None
    lon: float | None = None


class Excursion(BaseModel):
    id: str
    name: str
    port_code: str
    port_name: str
    duration_hours: float
    price_from_usd: float
    category: str
    description: str
    highlights: list[str] = []
    difficulty: str = "easy"
    min_age: int | None = None
    image_url: str = ""
    booking_url: str = ""


class Ship(BaseModel):
    id: str
    name: str
    year_built: int
    last_refurbished: int | None = None
    gross_tonnage: int
    guest_capacity: int
    crew_count: int
    decks: int
    description: str
    highlights: list[str] = []
    amenities: list[str] = []
    dining_venues: list[str] = []
    cabin_categories: list[str] = []
    image_url: str = ""


class Itinerary(BaseModel):
    day: int
    port_code: str
    port_name: str
    arrival: str | None = None
    departure: str | None = None
    is_sea_day: bool = False


class CabinCategory(BaseModel):
    code: str
    name: str
    price_from_usd: float
    description: str = ""
    max_occupancy: int = 2


class Cruise(BaseModel):
    id: str
    voyage_code: str
    name: str
    ship_id: str
    ship_name: str
    departure_date: date
    return_date: date
    duration_nights: int
    region: str
    departure_port: str
    departure_port_name: str
    destination_ports: list[str] = []
    itinerary: list[Itinerary] = []
    cabin_categories: list[CabinCategory] = []
    price_from_usd: float
    original_price_usd: float | None = None
    is_sale: bool = False
    sale_label: str = ""
    description: str
    highlights: list[str] = []
    included_amenities: list[str] = []
    themes: list[str] = []
    image_url: str = ""
    booking_url: str = ""
    availability: str = "available"
    raw: dict[str, Any] = Field(default_factory=dict, exclude=True)
