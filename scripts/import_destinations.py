import json
from pathlib import Path

from sqlalchemy import text

from hello import app
from extensions import db
from models.destination import Destination


# Chemin vers le fichier JSON
BASE_DIR = Path(__file__).resolve().parent.parent
JSON_FILE = BASE_DIR / "data" / "destinations.json"


def import_destinations():

    with app.app_context():

        # 1. Lire le fichier JSON
        with open(JSON_FILE, "r", encoding="utf-8") as file:
            destinations_data = json.load(file)

        imported = 0
        skipped = 0

        try:

            # 2. Parcourir les destinations
            for item in destinations_data:

                # Vérifier si la destination existe déjà
                existing = db.session.get(Destination, item["id"])

                if existing:
                    print(f"Skipping {item['city']} - already exists")
                    skipped += 1
                    continue

                # 3. Créer un objet Destination
                destination = Destination(**item)

                # 4. Ajouter à la session SQLAlchemy
                db.session.add(destination)

                imported += 1

            # Envoyer les données à PostgreSQL
            db.session.flush()

            # Synchroniser la séquence automatique des IDs
            db.session.execute(text("""
                SELECT setval(
                    pg_get_serial_sequence('destinations', 'id'),
                    (SELECT MAX(id) FROM destinations),
                    true
                )
            """))

            # Valider la transaction
            db.session.commit()

            print(f"\nImport completed!")
            print(f"Imported: {imported}")
            print(f"Skipped: {skipped}")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    import_destinations()