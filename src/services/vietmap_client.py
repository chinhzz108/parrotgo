"""Compatibility imports. Implementation lives in src.services.maps."""

from src.services.maps.candidates import (
    _candidate,
    _components,
    _deduplicate_destination_branches,
    _match_score,
    _result,
    ambiguous_result,
)
from src.services.maps.client import (
    VietmapClient,
    vietmap_client,
)
from src.services.maps.fixtures import (
    MOCK_VIETMAP_FIXTURES,
)
from src.services.maps.normalization import (
    ADMIN_PREFIX,
    CAMPUS_POI_KEYWORDS,
    GENERIC_BRANDS,
    POI_PREFIX,
    STREET_SUFFIX,
    UNIQUE_NATIONAL_POIS,
    _explicit_city,
    _is_multi_branch_entity,
    _normalize_alley_notation,
    _poi_core,
    _strip_admin_prefix,
    _strip_house_prefix,
    _strip_poi_prefix,
    _text_key,
    normalize_lookup_key,
    preprocess_spoken_address,
)

__all__ = [
    "ADMIN_PREFIX",
    "CAMPUS_POI_KEYWORDS",
    "GENERIC_BRANDS",
    "MOCK_VIETMAP_FIXTURES",
    "POI_PREFIX",
    "STREET_SUFFIX",
    "UNIQUE_NATIONAL_POIS",
    "VietmapClient",
    "_candidate",
    "_components",
    "_deduplicate_destination_branches",
    "_explicit_city",
    "_is_multi_branch_entity",
    "_match_score",
    "_normalize_alley_notation",
    "_poi_core",
    "_result",
    "_strip_admin_prefix",
    "_strip_house_prefix",
    "_strip_poi_prefix",
    "_text_key",
    "ambiguous_result",
    "normalize_lookup_key",
    "preprocess_spoken_address",
    "vietmap_client",
]
