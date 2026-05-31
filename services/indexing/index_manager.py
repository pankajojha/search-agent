"""Creates and manages OpenSearch index mappings for all product types."""

import structlog
from services.indexing.opensearch_client import get_opensearch_client
from services.indexing.embeddings import EMBEDDING_DIM

log = structlog.get_logger(__name__)

_KNN_SETTINGS = {
    "settings": {
        "index": {
            "knn": True,
            "knn.algo_param.ef_search": 100,
            "number_of_shards": 2,
            "number_of_replicas": 1,
        }
    }
}

_EMBEDDING_FIELD = {
    "type": "knn_vector",
    "dimension": EMBEDDING_DIM,
    "method": {
        "name": "hnsw",
        "space_type": "cosinesimil",
        "engine": "nmslib",
        "parameters": {"ef_construction": 128, "m": 24},
    },
}

INDEX_MAPPINGS: dict[str, dict] = {
    "hal-cruises": {
        **_KNN_SETTINGS,
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "voyage_code": {"type": "keyword"},
                "name": {"type": "text", "analyzer": "english"},
                "ship_name": {"type": "keyword"},
                "departure_date": {"type": "date"},
                "return_date": {"type": "date"},
                "duration_nights": {"type": "integer"},
                "region": {"type": "keyword"},
                "departure_port_name": {"type": "keyword"},
                "destination_ports": {"type": "keyword"},
                "price_from_usd": {"type": "float"},
                "is_sale": {"type": "boolean"},
                "sale_label": {"type": "keyword"},
                "description": {"type": "text", "analyzer": "english"},
                "highlights": {"type": "text", "analyzer": "english"},
                "themes": {"type": "keyword"},
                "included_amenities": {"type": "keyword"},
                "availability": {"type": "keyword"},
                "image_url": {"type": "keyword", "index": False},
                "booking_url": {"type": "keyword", "index": False},
                "embed_text": {"type": "text", "index": False},
                "embedding": _EMBEDDING_FIELD,
            }
        },
    },
    "hal-ships": {
        **_KNN_SETTINGS,
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "name": {"type": "text", "analyzer": "english", "fields": {"keyword": {"type": "keyword"}}},
                "year_built": {"type": "integer"},
                "gross_tonnage": {"type": "integer"},
                "guest_capacity": {"type": "integer"},
                "description": {"type": "text", "analyzer": "english"},
                "highlights": {"type": "text", "analyzer": "english"},
                "amenities": {"type": "keyword"},
                "dining_venues": {"type": "keyword"},
                "image_url": {"type": "keyword", "index": False},
                "embed_text": {"type": "text", "index": False},
                "embedding": _EMBEDDING_FIELD,
            }
        },
    },
    "hal-excursions": {
        **_KNN_SETTINGS,
        "mappings": {
            "properties": {
                "id": {"type": "keyword"},
                "name": {"type": "text", "analyzer": "english"},
                "port_code": {"type": "keyword"},
                "port_name": {"type": "keyword"},
                "duration_hours": {"type": "float"},
                "price_from_usd": {"type": "float"},
                "category": {"type": "keyword"},
                "description": {"type": "text", "analyzer": "english"},
                "difficulty": {"type": "keyword"},
                "min_age": {"type": "integer"},
                "image_url": {"type": "keyword", "index": False},
                "booking_url": {"type": "keyword", "index": False},
                "embed_text": {"type": "text", "index": False},
                "embedding": _EMBEDDING_FIELD,
            }
        },
    },
    "hal-ports": {
        **_KNN_SETTINGS,
        "mappings": {
            "properties": {
                "code": {"type": "keyword"},
                "name": {"type": "text", "analyzer": "english", "fields": {"keyword": {"type": "keyword"}}},
                "country": {"type": "keyword"},
                "region": {"type": "keyword"},
                "description": {"type": "text", "analyzer": "english"},
                "image_url": {"type": "keyword", "index": False},
                "embed_text": {"type": "text", "index": False},
                "embedding": _EMBEDDING_FIELD,
            }
        },
    },
    "hal-site-content": {
        **_KNN_SETTINGS,
        "mappings": {
            "properties": {
                "url": {"type": "keyword"},
                "page_type": {"type": "keyword"},
                "title": {"type": "text", "analyzer": "english"},
                "body_text": {"type": "text", "analyzer": "english"},
                "image_url": {"type": "keyword", "index": False},
                "embed_text": {"type": "text", "index": False},
                "embedding": _EMBEDDING_FIELD,
                "indexed_at": {"type": "date"},
            }
        },
    },
}


def create_all_indexes(delete_existing: bool = False) -> None:
    client = get_opensearch_client()
    for index_name, mapping in INDEX_MAPPINGS.items():
        if delete_existing and client.indices.exists(index=index_name):
            client.indices.delete(index=index_name)
            log.info("index_deleted", index=index_name)
        if not client.indices.exists(index=index_name):
            client.indices.create(index=index_name, body=mapping)
            log.info("index_created", index=index_name)
        else:
            log.info("index_exists", index=index_name)
