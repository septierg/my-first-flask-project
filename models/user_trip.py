
from extensions import db


class UserTrip(db.Model):

    __tablename__ = "user_trips"

    id = db.Column(
        db.Integer,
        primary_key=True
    )

    # Relation avec User
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )

    # Relation avec Destination
    destination_id = db.Column(
        db.Integer,
        db.ForeignKey("destinations.id"),
        nullable=False
    )

    # Statut du voyage : visited ou planned
    status = db.Column(
        db.String(20),
        nullable=False,
        default="planned"
    )

    # Date de visite ou date prévue
    travel_date = db.Column(
        db.Date,
        nullable=True
    )

    # Commentaire personnel
    comment = db.Column(
        db.Text,
        nullable=True
    )

    # Personal photo associated with the trip
    # Stores only the generated filename, not the image itself.
    photo_filename = db.Column(
        db.String(255),
        nullable=True
    )

    # Note sur 5
    rating = db.Column(
        db.Integer,
        nullable=True
    )

    # Date de création de l'enregistrement
    created_at = db.Column(
        db.DateTime(timezone=True),
        server_default=db.func.now(),
        nullable=False
    )

    # Contraintes de validation PostgreSQL
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('visited', 'planned')",
            name="check_user_trip_status"
        ),
        db.CheckConstraint(
            "rating IS NULL OR (rating >= 1 AND rating <= 5)",
            name="check_user_trip_rating"
        ),
    )

    # Relations SQLAlchemy
    user = db.relationship(
        "User",
        back_populates="trips"
    )

    destination = db.relationship(
        "Destination",
        back_populates="trips"
    )

    def __repr__(self):
        return (
            f"<UserTrip user_id={self.user_id} "
            f"destination_id={self.destination_id} "
            f"status={self.status}>"
        )
