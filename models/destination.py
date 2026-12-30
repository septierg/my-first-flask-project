
from extensions import db


class Destination(db.Model):

    __tablename__ = "destinations"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    city = db.Column(
        db.String(100),
        nullable=False
    )

    country = db.Column(
        db.String(100),
        nullable=False
    )

    # Clé normalisée pour empêcher les doublons.
    # Nullable temporairement pendant la migration
    # et le remplissage des destinations existantes.
    normalized_key = db.Column(
        db.String(220),
        unique=True,
        nullable=False
    )

    # Moderation status for community destinations.
    # Existing catalogue destinations remain approved.
    status = db.Column(
        db.String(20),
        nullable=False,
        default="approved",
        server_default="approved"
    )

    # Informations facultatives pour les destinations communautaires.
    description = db.Column(
        db.Text,
        nullable=True
    )

    category = db.Column(
        db.String(50),
        nullable=False,
        default="Other"
    )

    price = db.Column(
        db.Float,
        nullable=True
    )

    rating = db.Column(
        db.Float,
        nullable=True
    )

    popularity = db.Column(
        db.String(100),
        nullable=True
    )

    image = db.Column(
        db.Text,
        nullable=True
    )

    latitude = db.Column(
        db.Float,
        nullable=True
    )

    longitude = db.Column(
        db.Float,
        nullable=True
    )

    image_filename = db.Column(
        db.String(255),
        nullable=True
    )

    # Utilisateur ayant créé la destination.
    # Null pour les destinations initiales du catalogue.
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )

    creator = db.relationship(
        "User",
        foreign_keys=[created_by_id],
        backref="created_destinations"
    )

    trips = db.relationship(
        "UserTrip",
        back_populates="destination"
    )

    def __repr__(self):
        return f"<Destination {self.city}, {self.country}>"
