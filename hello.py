from models.destination import Destination
from models.user import User
from models.user_trip import UserTrip
from flask import Flask, render_template, request, jsonify, abort, current_app, send_from_directory
from markupsafe import escape
from extensions import db, migrate, login_manager

from pathlib import Path
from flask_login import current_user

from routes.auth_routes import auth as auth_blueprint
from forms.auth_forms import LogoutForm

from services.destination_service import (
    get_destinations_with_weather,
    get_destination_with_weather
)
from services.destination_permissions import can_edit_destination

app = Flask(__name__)

# Charger la configuration
app.config.from_object('config.Config')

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

    # Load destination information and weather.
    destination = get_destination_with_weather(destination_id)

    if destination is None:
        abort(404)

    # Retrieve the SQLAlchemy destination object
    # to evaluate editing permissions.
    destination_record = db.session.get(
        Destination,
        destination_id
    )

    can_edit = False

    if current_user.is_authenticated and destination_record:

        can_edit = can_edit_destination(
            destination_record,
            current_user
        )

    return render_template(
        "destination.html",
        destination=destination,
        can_edit_destination=can_edit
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