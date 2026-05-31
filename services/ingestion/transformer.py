"""Transforms raw ingested data into enriched text for embedding."""

from shared.models import Cruise, Ship, Excursion, Port
from services.ingestion.crawler import CrawledPage


def cruise_to_embed_text(c: Cruise) -> str:
    ports = ", ".join(c.destination_ports) if c.destination_ports else "various ports"
    highlights = ". ".join(c.highlights) if c.highlights else ""
    amenities = ", ".join(c.included_amenities) if c.included_amenities else ""
    themes = ", ".join(c.themes) if c.themes else ""
    return (
        f"{c.name} aboard {c.ship_name}. "
        f"{c.duration_nights}-night {c.region} cruise departing {c.departure_date} from {c.departure_port_name}. "
        f"Visits: {ports}. "
        f"{c.description} "
        f"{highlights} "
        f"Themes: {themes}. Included: {amenities}."
    )


def ship_to_embed_text(s: Ship) -> str:
    highlights = ". ".join(s.highlights) if s.highlights else ""
    amenities = ", ".join(s.amenities) if s.amenities else ""
    return (
        f"{s.name} — Holland America Line ship. "
        f"Built {s.year_built}, {s.gross_tonnage:,} gross tons, {s.guest_capacity:,} guests. "
        f"{s.description} {highlights} Amenities: {amenities}."
    )


def excursion_to_embed_text(e: Excursion) -> str:
    highlights = ". ".join(e.highlights) if e.highlights else ""
    return (
        f"{e.name} shore excursion in {e.port_name}. "
        f"Category: {e.category}. Duration: {e.duration_hours} hours. "
        f"{e.description} {highlights}"
    )


def port_to_embed_text(p: Port) -> str:
    return f"{p.name}, {p.country} ({p.region}). {p.description}"


def crawled_page_to_embed_text(page: CrawledPage) -> str:
    return f"{page.title}. {page.body_text}"


def cruise_to_opensearch_doc(c: Cruise, embedding: list[float]) -> dict:
    return {
        "id": c.id,
        "voyage_code": c.voyage_code,
        "name": c.name,
        "ship_id": c.ship_id,
        "ship_name": c.ship_name,
        "departure_date": c.departure_date.isoformat(),
        "return_date": c.return_date.isoformat(),
        "duration_nights": c.duration_nights,
        "region": c.region,
        "departure_port": c.departure_port,
        "departure_port_name": c.departure_port_name,
        "destination_ports": c.destination_ports,
        "price_from_usd": c.price_from_usd,
        "original_price_usd": c.original_price_usd,
        "is_sale": c.is_sale,
        "sale_label": c.sale_label,
        "description": c.description,
        "highlights": c.highlights,
        "included_amenities": c.included_amenities,
        "themes": c.themes,
        "image_url": c.image_url,
        "booking_url": c.booking_url,
        "availability": c.availability,
        "cabin_categories": [
            {"code": cc.code, "name": cc.name, "price_from_usd": cc.price_from_usd}
            for cc in c.cabin_categories
        ],
        "embed_text": cruise_to_embed_text(c),
        "embedding": embedding,
    }


def ship_to_opensearch_doc(s: Ship, embedding: list[float]) -> dict:
    return {
        "id": s.id,
        "name": s.name,
        "year_built": s.year_built,
        "gross_tonnage": s.gross_tonnage,
        "guest_capacity": s.guest_capacity,
        "description": s.description,
        "highlights": s.highlights,
        "amenities": s.amenities,
        "dining_venues": s.dining_venues,
        "image_url": s.image_url,
        "embed_text": ship_to_embed_text(s),
        "embedding": embedding,
    }


def excursion_to_opensearch_doc(e: Excursion, embedding: list[float]) -> dict:
    return {
        "id": e.id,
        "name": e.name,
        "port_code": e.port_code,
        "port_name": e.port_name,
        "duration_hours": e.duration_hours,
        "price_from_usd": e.price_from_usd,
        "category": e.category,
        "description": e.description,
        "highlights": e.highlights,
        "difficulty": e.difficulty,
        "min_age": e.min_age,
        "image_url": e.image_url,
        "booking_url": e.booking_url,
        "embed_text": excursion_to_embed_text(e),
        "embedding": embedding,
    }


def port_to_opensearch_doc(p: Port, embedding: list[float]) -> dict:
    return {
        "code": p.code,
        "name": p.name,
        "country": p.country,
        "region": p.region,
        "description": p.description,
        "image_url": p.image_url,
        "embed_text": port_to_embed_text(p),
        "embedding": embedding,
    }
