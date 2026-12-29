from models.destination import Destination
from models.user import User
from models.user_trip import UserTrip
from flask import Flask, render_template, request, jsonify, abort, current_app, send_from_directory
from markupsafe import escape
from extensions import db, migrate, login_manager, csrf

from pathlib import Path
from flask_login import current_user

from routes.auth_routes import auth as auth_blueprint
from forms.auth_forms import LogoutForm
from sqlalchemy.orm import joinedload

from services.destination_service import (
    get_destinations_with_weather,
    get_destination_with_weather
)
from services.destination_permissions import can_edit_destination

app = Flask(__name__)

# Charger la configuration
app.config.from_object('config.Config')

# CSRF Protection
csrf.init_app(app)

# Connecter SQLAlchemy à Flask
db.init_app(app)

# Connecter Flask-Migrate à Flask
migrate.init_app(app, db)

# Login Manager
login_manager.init_app(app)

# Register
app.register_blueprint(auth_blueprint)

# Logout
@app.context_processor
def inject_logout_form():
    return {
        "logout_form": LogoutForm()
    }



# Home route
@app.route('/')
@app.route('/<name>')
def hello(name=None):

    # Retrieve destinations from PostgreSQL.
    destinations = get_destinations_with_weather()

    # Build dynamic category list from available destinations.
    category_labels = {}

    for destination in destinations:

        category_name = (
            destination.get("category") or ""
        ).strip()

        if category_name:

            category_labels.setdefault(
                category_name.casefold(),
                category_name
            )

    # Sort categories alphabetically.
    categories = sorted(
        category_labels.values(),
        key=str.casefold
    )

    return render_template(
        'hello.html',
        person=name,
        destinations=destinations,
        categories=categories
    )

#returning firt letter of user first name
def first_letter_name(name):
    return name.capitalize()
app.jinja_env.globals['first_letter_name'] = first_letter_name


#destination route
# Destination items - AJAX category filtering
@app.route('/destinations/items')
def get_destinations():

    selected_category = request.args.get(
        'category',
        ''
    ).strip()

    destinations = get_destinations_with_weather()

    if selected_category:

        filtered_destinations = [
            destination
            for destination in destinations
            if (
                destination.get('category') or ''
            ).strip().casefold() == selected_category.casefold()
        ]

    else:

        filtered_destinations = destinations

    return jsonify(filtered_destinations)



# Destination details
@app.route('/destinations/<int:destination_id>')
def show_destination(destination_id):

    destination = get_destination_with_weather(destination_id)

    if destination is None:
        abort(404)

    destination_record = db.session.get(Destination, destination_id)

    can_edit = False

    if current_user.is_authenticated and destination_record:
        can_edit = can_edit_destination(
            destination_record,
            current_user
        )

    # Community statistics for this destination
    community_stats = db.session.query(
        db.func.count(UserTrip.id),
        db.func.avg(UserTrip.rating)
    ).filter(
        UserTrip.destination_id == destination_id,
        UserTrip.status == "visited"
    ).one()

    community_visit_count = community_stats[0]
    community_average_rating = community_stats[1]

    # Latest community experiences for this destination
    latest_community_trips = (
        UserTrip.query
        .options(
            joinedload(UserTrip.user)
        )
        .filter(
            UserTrip.destination_id == destination_id,
            UserTrip.status == "visited"
        )
        .order_by(
            UserTrip.travel_date.desc().nullslast(),
            UserTrip.created_at.desc()
        )
        .limit(3)
        .all()
    )

    return render_template(
        "destination.html",
        destination=destination,
        can_edit_destination=can_edit,
        community_visit_count=community_visit_count,
        community_average_rating=community_average_rating,
        latest_community_trips=latest_community_trips
    )



# Public destination image
@app.route("/destination-image/<int:destination_id>")
def destination_image(destination_id):

    # Retrieve the destination.
    destination = db.session.get(
        Destination,
        destination_id
    )

    if not destination or not destination.image_filename:
        abort(404)

    # Dedicated folder for destination images.
    upload_folder = (
        Path(current_app.instance_path)
        / "uploads"
        / "destination_photos"
    )

    return send_from_directory(
        upload_folder,
        destination.image_filename
    )



# Community (public page)
@app.route("/community")
def community():

    page = request.args.get("page", 1, type=int)

    # Community statistics
    stats = db.session.query(
        db.func.count(UserTrip.id),
        db.func.count(db.func.distinct(UserTrip.user_id)),
        db.func.count(db.func.distinct(UserTrip.destination_id)),
        db.func.avg(UserTrip.rating)
    ).filter(
        UserTrip.status == "visited"
    ).one()

    community_stats = {
        "total_experiences": stats[0],
        "total_travelers": stats[1],
        "total_destinations": stats[2],
        "average_rating": stats[3]
    }

    # Top 3 most visited destinations
    top_destinations = (
        db.session.query(
            Destination.city,
            Destination.country,
            db.func.count(UserTrip.id).label("visit_count"),
            db.func.avg(UserTrip.rating).label("average_rating")
        )
        .join(
            UserTrip,
            UserTrip.destination_id == Destination.id
        )
        .filter(UserTrip.status == "visited")
        .group_by(
            Destination.id,
            Destination.city,
            Destination.country
        )
        .order_by(
            db.func.count(UserTrip.id).desc(),
            db.func.avg(UserTrip.rating).desc()
        )
        .limit(3)
        .all()
    )

    # Paginated community experiences
    pagination = (
        UserTrip.query
        .options(
            joinedload(UserTrip.user),
            joinedload(UserTrip.destination)
        )
        .filter(UserTrip.status == "visited")
        .order_by(
            UserTrip.travel_date.desc().nullslast(),
            UserTrip.created_at.desc()
        )
        .paginate(
            page=page,
            per_page=6,
            error_out=False
        )
    )

    return render_template(
        "community.html",
        trips=pagination.items,
        pagination=pagination,
        community_stats=community_stats,
        top_destinations=top_destinations
    )



@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


@app.route('/user/<username>')
def show_user_profile(username):
    # show the user profile for that user
    return f'User {escape(username)}'

@app.route('/post/<int:post_id>')
def show_post(post_id):
    # show the post with the given id, the id is an integer
    return f'Post {post_id}'

if __name__ == '__main__':
    app.run(debug=True)