import logging
import re
from datetime import datetime

import requests
from waste_collection_schedule import Collection, Icons
from waste_collection_schedule.exceptions import (
    SourceArgumentNotFound,
    SourceArgumentRequired,
)

_LOGGER = logging.getLogger(__name__)

TITLE = "MPO Kraków"
DESCRIPTION = "Source script for MPO Kraków"
URL = "https://harmonogram.mpo.krakow.pl/"
TEST_CASES = {
    "Romanowicza 1 DM": {"street_name": "Romanowicza", "building_number": "1 DM"},
    "Na Wrzosach 43 DJ": {"street_name": "Na Wrzosach", "building_number": "43 DJ"},
    "Świtezianki 7 DB": {"street_name": "Świtezianki", "building_number": "7 DB"},
    "Przewóz 40d DW": {"street_name": "Przewóz", "building_number": "40d DW"},
    "Rytownicza 5 (no property type)": {
        "street_name": "Rytownicza",
        "building_number": "5",
    },
}

API_URL = "https://harmonogram.mpo.krakow.pl/api.php"
TIMEOUT = 30

# Flag in the API response -> waste type name. The names match the ones the
# previous (PDF based) version of this source returned.
WASTE_TYPES = {
    "f_black": "Zmieszane",
    "f_brown": "Bio",
    "f_blue": "Papier",
    "f_yellow": "Tworzywa sztuczne",
    "f_green": "Szkło",
    "f_garden": "Zielone",
    "f_barrel": "Odpady kuchenne (beczka)",
}

ICON_MAP = {
    "Zmieszane": Icons.GENERAL_WASTE,
    "Bio": Icons.ORGANIC,
    "Papier": Icons.PAPER,
    "Tworzywa sztuczne": Icons.RECYCLING,
    "Szkło": Icons.GLASS,
    "Zielone": Icons.GARDEN,
    "Odpady kuchenne (beczka)": Icons.ORGANIC,
}

# Property type shown next to the building number on the MPO website,
# e.g. "DJ" (single-family house) or "DM" (multi-family building).
PROPERTY_TYPE_REGEX = re.compile(r"^[A-Z]{2}$")


def _normalize(value: str) -> str:
    """Lowercase and drop all whitespace, so "40d" equals "40 D"."""
    return re.sub(r"\s+", "", value).casefold()


class Source:
    def __init__(self, street_name: str, building_number: str):
        if not street_name or not street_name.strip():
            raise SourceArgumentRequired(
                argument="street_name",
                reason="Street name is required to search for the collection schedule.",
            )

        if not building_number or not str(building_number).strip():
            raise SourceArgumentRequired(
                argument="building_number",
                reason="Building number is required to search for the collection schedule.",
            )

        self._street_name = street_name.strip()
        self._building_number = str(building_number).strip()

        # "5 DJ" -> number "5", property type "DJ". The property type is
        # optional and only used to pick one of several matching addresses.
        parts = self._building_number.upper().split()
        if len(parts) > 1 and PROPERTY_TYPE_REGEX.match(parts[-1]):
            self._property_type: str | None = parts[-1]
            parts = parts[:-1]
        else:
            self._property_type = None
        self._house_number = " ".join(parts)

    def _get_property_id(self, session: requests.Session) -> int:
        response = session.get(
            API_URL,
            params={
                "action": "search",
                "q": f"{self._street_name} {self._house_number}",
            },
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        results = response.json()

        if not isinstance(results, list):
            raise ValueError(f"Unexpected response from MPO Kraków: {results!r}")

        street = self._street_name.casefold()
        on_street = [
            r for r in results if street in str(r.get("full_address", "")).casefold()
        ]
        if not on_street:
            raise SourceArgumentNotFound("street_name", self._street_name)

        # The search also returns e.g. "11" and "19 a" when asked for "1".
        number = _normalize(self._house_number)
        candidates = [
            r for r in on_street if _normalize(str(r.get("house_number", ""))) == number
        ]
        if not candidates:
            raise SourceArgumentNotFound("building_number", self._building_number)

        if self._property_type is not None:
            typed = [
                r
                for r in candidates
                if str(r.get("property_type", "")).upper() == self._property_type
            ]
            if not typed:
                raise SourceArgumentNotFound("building_number", self._building_number)
            candidates = typed

        if len(candidates) > 1:
            _LOGGER.warning(
                "Found %d addresses matching %s %s, using the first one (%s). "
                "Add the property type (e.g. DJ, DM) to building_number to pick another.",
                len(candidates),
                self._street_name,
                self._building_number,
                candidates[0].get("full_address"),
            )

        return candidates[0]["id"]

    def fetch(self) -> list[Collection]:
        session = requests.Session()

        property_id = self._get_property_id(session)
        _LOGGER.debug(
            "Found property id %s for %s %s",
            property_id,
            self._street_name,
            self._building_number,
        )

        response = session.get(
            API_URL,
            params={"action": "schedule", "property_id": property_id},
            timeout=TIMEOUT,
        )
        response.raise_for_status()
        data = response.json()

        entries: list[Collection] = []
        for pickup in data.get("pickups", []):
            date = datetime.strptime(pickup["pickup_date"], "%Y-%m-%d").date()
            for flag, waste_type in WASTE_TYPES.items():
                if pickup.get(flag):
                    entries.append(
                        Collection(
                            date=date,
                            t=waste_type,
                            icon=ICON_MAP.get(waste_type),
                        )
                    )

        return entries
