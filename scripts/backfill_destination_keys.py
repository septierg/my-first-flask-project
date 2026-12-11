
from hello import app
from extensions import db
from models.destination import Destination
from services.destination_normalizer import build_destination_key


with app.app_context():

    destinations = Destination.query.order_by(
        Destination.id
    ).all()

    seen_keys = {}

    try:
        for destination in destinations:

            normalized_key = build_destination_key(
                destination.city,
                destination.country
            )

            # Détecter d'éventuels doublons avant l'enregistrement.
            if normalized_key in seen_keys:
                other_id = seen_keys[normalized_key]

                raise ValueError(
                    f"Duplicate destination detected: "
                    f"{destination.city}, {destination.country}. "
                    f"Conflicting destination IDs: "
                    f"{other_id} and {destination.id}"
                )

            seen_keys[normalized_key] = destination.id

            destination.normalized_key = normalized_key

        db.session.commit()

        print(
            f"Successfully updated {len(destinations)} destinations."
        )

        for destination in destinations:
            print(
                f"{destination.id}: "
                f"{destination.city}, {destination.country} "
                f"-> {destination.normalized_key}"
            )

    except Exception:
        db.session.rollback()
        raise
