
import re
import unicodedata


def normalize_location_part(value: str) -> str:
    """
    Normalise une ville ou un pays :
    - minuscules
    - suppression des accents
    - suppression des apostrophes
    - ponctuation remplacée par des espaces
    - espaces multiples supprimés
    """

    value = value.strip().casefold()

    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        character
        for character in value
        if not unicodedata.combining(character)
    )

    # Uniformiser les apostrophes.
    value = value.replace("'", "").replace("’", "")

    # Remplacer les autres caractères de ponctuation
    # par des espaces.
    value = re.sub(r"[^\w]+", " ", value, flags=re.UNICODE)

    # Supprimer les espaces multiples.
    value = re.sub(r"\s+", " ", value).strip()

    return value


def build_destination_key(city: str, country: str) -> str:
    """
    Construit une clé unique à partir de la ville et du pays.
    """

    normalized_city = normalize_location_part(city)
    normalized_country = normalize_location_part(country)

    if not normalized_city or not normalized_country:
        raise ValueError("La ville et le pays sont obligatoires.")

    return f"{normalized_city}|{normalized_country}"


def format_location_name(value: str) -> str:
    """
    Format a city or country name for display.

    - Removes surrounding and repeated spaces.
    - Preserves existing mixed capitalization (e.g. McAllen).
    - Formats fully lowercase or uppercase names (e.g. vancouver).
    - Preserves common country abbreviations.
    """

    if not isinstance(value, str):
        raise ValueError("Location name must be a string.")

    value = unicodedata.normalize("NFC", value)
    value = re.sub(r"\s+", " ", value).strip()

    if not value:
        raise ValueError("Location name cannot be empty.")

    # Format names entered entirely in lowercase or uppercase.
    has_letters = any(character.isalpha() for character in value)

    if has_letters and (value.islower() or value.isupper()):
        value = value.title()

    # Restore common abbreviations after title formatting.
    abbreviations = {
        "us": "US",
        "usa": "USA",
        "uk": "UK",
        "uae": "UAE",
    }

    value = re.sub(
        r"\b(Usa|Us|Uk|Uae)\b",
        lambda match: abbreviations[match.group().casefold()],
        value
    )

    return value

