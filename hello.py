from flask import Flask
from markupsafe import escape
from flask import render_template
from flask import request, jsonify


from flask import Flask, render_template

app = Flask(__name__)

destinations = [
    {
        "id": 1,
        "city": "Bali",
        "country": "Indonesia",
        "description": "Discover tropical beaches, beautiful rice terraces and a unique cultural experience.",
        "category": "Beach & Nature",
        "price": 85,
        "rating": 4.9,
        "popularity": "Very popular",
        "image": "https://images.unsplash.com/photo-1537996194471-e657df975ab4?w=800"
    },
    {
        "id": 2,
        "city": "Kyoto",
        "country": "Japan",
        "description": "Explore traditional temples, Japanese gardens and authentic local cuisine.",
        "category": "Culture",
        "price": 110,
        "rating": 4.8,
        "popularity": "Trending",
        "image": "https://images.unsplash.com/photo-1493976040374-85c8e12f0c0e?w=800"
    },
    {
        "id": 3,
        "city": "Santorini",
        "country": "Greece",
        "description": "Enjoy spectacular sunsets, white architecture and beautiful Mediterranean views.",
        "category": "Beach & Relax",
        "price": 150,
        "rating": 4.9,
        "popularity": "Very popular",
        "image": "https://images.unsplash.com/photo-1533105079780-92b9be482077?w=800"
    },
    {
        "id": 4,
        "city": "Swiss Alps",
        "country": "Switzerland",
        "description": "Experience breathtaking mountain landscapes, hiking trails and alpine villages.",
        "category": "Adventure",
        "price": 180,
        "rating": 4.7,
        "popularity": "Popular",
        "image": "https://images.unsplash.com/photo-1531366936337-7c912a4589a7?w=800"
    },
    {
        "id": 5,
        "city": "Marrakech",
        "country": "Morocco",
        "description": "Discover colorful souks, traditional riads and unforgettable Moroccan food.",
        "category": "Culture",
        "price": 65,
        "rating": 4.8,
        "popularity": "Trending",
        "image": "https://images.unsplash.com/photo-1539020140153-e479b8c22e70?w=800"
    },
    {
        "id": 6,
        "city": "New York",
        "country": "United States",
        "description": "Explore iconic landmarks, museums, restaurants and the energy of the city.",
        "category": "City Break",
        "price": 220,
        "rating": 4.6,
        "popularity": "Popular",
        "image": "https://images.unsplash.com/photo-1496442226666-8d4d0e62e6e9?w=800"
    }
]

#hello route test
@app.route('/')
@app.route('/<name>')
def hello(name=None):
    return render_template(
        'hello.html', 
        person=name, 
        destinations=destinations
    )

#returning firt letter of user first name
def first_letter_name(name):
    return name.capitalize()
app.jinja_env.globals['first_letter_name'] = first_letter_name


#destination route
@app.route('/destinations/items')
def get_destinations():
    category = request.args.get('category')

    #C'est une list comprehension Python.
    #Parcourt chaque destination destination['category'], Récupère sa catégorie .lower(), Convertit en minuscules category.lower() in ET Vérifie si la catégorie recherchée est contenue dans celle de la destination
    filtered_destinations = [
        destination
        for destination in destinations
        if category.lower() in destination['category'].lower()
    ]
    return jsonify(filtered_destinations)


@app.route('/destinations/<int:destination_id>')
def show_destination(destination_id):

    #next() récupère le premier résultat trouvé. Si aucun résultat n'existe, il retourne None.
    destination = next(
        (destination for destination in destinations
         if destination['id'] == destination_id),
        None
    )

    if destination is None:
        return "Destination not found", 404

    return render_template(
        'destination.html',
        destination=destination
    )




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