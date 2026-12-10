from extensions import db


class Destination(db.Model):

    __tablename__ = "destinations"

    id = db.Column(db.Integer, primary_key=True)

    city = db.Column(db.String(100), nullable=False)

    country = db.Column(db.String(100), nullable=False)

    description = db.Column(db.Text, nullable=False)

    category = db.Column(db.String(50), nullable=False)

    price = db.Column(db.Float, nullable=False)

    rating = db.Column(db.Float, nullable=False)

    popularity = db.Column(db.String(100))

    image = db.Column(db.Text, nullable=False)

    latitude = db.Column(db.Float, nullable=False)

    longitude = db.Column(db.Float, nullable=False)

    trips = db.relationship(
        "UserTrip",
        back_populates="destination"
    )

    def __repr__(self):
        return f"<Destination {self.city}, {self.country}>"

