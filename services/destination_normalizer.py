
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
