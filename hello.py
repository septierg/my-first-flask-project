from models.destination import Destination
from models.user import User
from models.user_trip import UserTrip
from flask import Flask, render_template, request, jsonify
from markupsafe import escape
from extensions import db, migrate, login_manager

from routes.auth_routes import auth as auth_blueprint
from forms.auth_forms import LogoutForm

from services.destination_service import get_destinations_with_weather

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


#basic route that call a function that load a json file of data
@app.route('/')
@app.route('/<name>')
def hello(name=None):
    return render_template(
        'hello.html', 
        person=name, 
        destinations=get_destinations_with_weather()
    )

#returning firt letter of user first name
def first_letter_name(name):
    return name.capitalize()
app.jinja_env.globals['first_letter_name'] = first_letter_name


#destination route
@app.route('/destinations/items')
def get_destinations():
    category = request.args.get('category')

    destinations = get_destinations_with_weather()

    if category:
        filtered_destinations = [
            destination
            for destination in destinations
            if category.lower() in destination['category'].lower()
        ]
    else:
        filtered_destinations = destinations

    return jsonify(filtered_destinations)




@app.route('/destinations/<int:destination_id>')
def show_destination(destination_id):

    destinations = get_destinations_with_weather()

    destination = next(
        (
            destination
            for destination in destinations
            if destination['id'] == destination_id
        ),
        None
    )

    if destination is None:
        return "Destination not found", 404

    return render_template(
        'destination.html',
        destination=destination
    )



@login_manager.user_loader
def load_user(user_id):
    try:
        return db.session.get(User, int(user_id))
    except (ValueError, TypeError):
        return None


@app.route("/bboy")
def bboy():
    name = request.args.get("name", "Bourik")
    return f"Hello, {escape(name)}!"

@app.route('/user/<username>')
def show_user_profile(username):
    # show the user profile for that user
    return f'User {escape(username)}'

@app.route('/post/<int:post_id>')
def show_post(post_id):
    # show the post with the given id, the id is an integer
    return f'Post {post_id}'

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        return "do_the_login()"
    else:
        return "show_the_login_form()"


if __name__ == '__main__':
    app.run(debug=True)