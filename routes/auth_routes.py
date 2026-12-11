
from pathlib import Path
from uuid import uuid4
from extensions import db
from models.user import User
from models.destination import Destination
from models.user_trip import UserTrip
from sqlalchemy.exc import IntegrityError
from services.destination_normalizer import build_destination_key

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    current_app,
    abort,
    send_from_directory,
    request
)
from flask_login import login_user, logout_user, current_user, login_required

from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image, UnidentifiedImageError

from forms.auth_forms import (
    RegistrationForm,
    LoginForm,
    LogoutForm,
    EditProfileForm,
    UserTripForm
)


auth = Blueprint("auth", __name__)

#dashboard
@auth.route("/dashboard")
@login_required
def dashboard():

    logout_form = LogoutForm()

    return render_template(
        "dashboard.html",
        logout_form=logout_form
    )


#add a trip

# Add a trip
@auth.route("/trips/add", methods=["GET", "POST"])
@login_required
def add_trip():

    form = UserTripForm()

    # Load existing destinations from PostgreSQL.
    destinations = Destination.query.order_by(
        Destination.city.asc()
    ).all()

    form.destination_id.choices = [
        (0, "-- Select a destination --")
    ] + [
        (
            destination.id,
            f"{destination.city}, {destination.country}"
        )
        for destination in destinations
    ]

    if form.validate_on_submit():

        use_new_destination = (
            form.destination_mode.data == "new"
        )

        normalized_key = None
        destination_reused = False

        try:

            # OPTION 1: Select an existing destination.
            if not use_new_destination:

                destination = db.session.get(
                    Destination,
                    form.destination_id.data
                )

                if not destination:

                    form.destination_id.errors.append(
                        "This destination is no longer available."
                    )

                    return render_template(
                        "add_trip.html",
                        form=form
                    )

            # OPTION 2: Create or reuse a destination.
            else:

                city = form.new_city.data.strip()
                country = form.new_country.data.strip()

                normalized_key = build_destination_key(
                    city,
                    country
                )

                # Check whether the destination already exists.
                destination = Destination.query.filter_by(
                    normalized_key=normalized_key
                ).first()

                if destination:

                    # Reuse the existing destination.
                    destination_reused = True

                else:

                    # Create a new community destination.
                    destination = Destination(
                        city=city,
                        country=country,
                        normalized_key=normalized_key,
                        category="Community",
                        created_by_id=current_user.id
                    )

                    db.session.add(destination)

                    # Insert destination before creating the trip.
                    db.session.flush()

            # Create the user's trip.
            trip = UserTrip(
                user_id=current_user.id,
                destination_id=destination.id,
                status=form.status.data,
                travel_date=form.travel_date.data,
                rating=form.rating.data,
                comment=(form.comment.data or "").strip() or None
            )

            db.session.add(trip)
            db.session.commit()

            if destination_reused:

                flash(
                    "This destination already exists. "
                    "We reused the existing catalogue entry.",
                    "info"
                )

            flash(
                "Your trip has been added successfully!",
                "success"
            )

            return redirect(url_for("auth.my_trips"))

        except IntegrityError:

            db.session.rollback()

            # Handle a possible simultaneous creation of
            # the same destination by another user.
            if use_new_destination and normalized_key:

                existing_destination = Destination.query.filter_by(
                    normalized_key=normalized_key
                ).first()

                if existing_destination:

                    try:

                        trip = UserTrip(
                            user_id=current_user.id,
                            destination_id=existing_destination.id,
                            status=form.status.data,
                            travel_date=form.travel_date.data,
                            rating=form.rating.data,
                            comment=(form.comment.data or "").strip() or None
                        )

                        db.session.add(trip)
                        db.session.commit()

                        flash(
                            "This destination was added by another user. "
                            "We reused the existing destination.",
                            "info"
                        )

                        flash(
                            "Your trip has been added successfully!",
                            "success"
                        )

                        return redirect(url_for("auth.my_trips"))

                    except Exception:

                        db.session.rollback()

                        current_app.logger.exception(
                            "Error while reusing an existing destination."
                        )

            flash(
                "Unable to save your trip. "
                "Please check the destination and try again.",
                "danger"
            )

        except ValueError as error:

            db.session.rollback()

            flash(str(error), "danger")

        except Exception:

            db.session.rollback()

            current_app.logger.exception(
                "Error while creating a trip."
            )

            flash(
                "An unexpected error occurred. Please try again.",
                "danger"
            )

    return render_template(
        "add_trip.html",
        form=form
    )


# My trips
@auth.route("/my-trips")
@login_required
def my_trips():

    trips = UserTrip.query.filter_by(
        user_id=current_user.id
    ).order_by(
        UserTrip.travel_date.desc()
    ).all()

    return render_template(
        "my_trips.html",
        trips=trips
    )


#edit profile
#edit_profile
@auth.route("/profile/edit", methods=["GET", "POST"])
@login_required
def edit_profile():

    form = EditProfileForm()

    # Préremplir les champs lors du premier affichage.
    if request.method == "GET":
        form.username.data = current_user.username
        form.email.data = current_user.email

    if form.validate_on_submit():

        old_image = current_user.profile_image
        new_image = None

        try:
            # Enregistrer la nouvelle photo si elle existe.
            if form.profile_image.data:
                new_image = save_profile_image(
                    form.profile_image.data
                )

            # Mettre à jour les informations de l'utilisateur.
            current_user.username = form.username.data.strip()
            current_user.email = form.email.data.strip().lower()

            # Remplacer la référence de la photo uniquement
            # si une nouvelle photo a été fournie.
            if new_image:
                current_user.profile_image = new_image

            # Enregistrer les modifications dans PostgreSQL.
            db.session.commit()

            # Supprimer l'ancienne photo après le commit.
            if new_image and old_image:
                old_image_path = (
                    Path(current_app.instance_path)
                    / "uploads"
                    / "profile_photos"
                    / old_image
                )

                try:
                    old_image_path.unlink(missing_ok=True)
                except OSError:
                    current_app.logger.exception(
                        "Impossible de supprimer l'ancienne photo."
                    )

            flash(
                "Votre profil a été mis à jour avec succès !",
                "success"
            )

            return redirect(url_for("auth.dashboard"))

        except ValueError as error:
            db.session.rollback()

            # Supprimer la nouvelle photo si la mise à jour échoue.
            if new_image:
                new_image_path = (
                    Path(current_app.instance_path)
                    / "uploads"
                    / "profile_photos"
                    / new_image
                )
                new_image_path.unlink(missing_ok=True)

            flash(str(error), "danger")

        except Exception:
            db.session.rollback()

            # Nettoyer la nouvelle photo en cas d'erreur.
            if new_image:
                new_image_path = (
                    Path(current_app.instance_path)
                    / "uploads"
                    / "profile_photos"
                    / new_image
                )
                new_image_path.unlink(missing_ok=True)

            current_app.logger.exception(
                "Erreur lors de la modification du profil."
            )

            flash(
                "Une erreur est survenue. Veuillez réessayer.",
                "danger"
            )

    return render_template(
        "edit_profile.html",
        form=form
    )


#logout
@auth.route("/logout", methods=["POST"])
@login_required
def logout():

    form = LogoutForm()

    if form.validate_on_submit():

        logout_user()

        flash(
            "You have been successfully logged out.",
            "success"
        )

        return redirect(url_for("auth.login"))

    flash(
        "Unable to log out. Please try again.",
        "danger"
    )

    return redirect(url_for("auth.dashboard"))


#profile-image
@auth.route("/profile-image/<int:user_id>")
@login_required
def profile_image(user_id):

    user = db.session.get(User, user_id)

    if not user or not user.profile_image:
        abort(404)

    upload_folder = (
        Path(current_app.instance_path)
        / "uploads"
        / "profile_photos"
    )

    return send_from_directory(
        upload_folder,
        user.profile_image
    )


#save_profile_image
def save_profile_image(file):
    """Vérifie et sauvegarde une photo de profil."""

    if not file or not file.filename:
        return None

    # Le dossier de stockage n'est pas public.
    upload_folder = (
        Path(current_app.instance_path)
        / "uploads"
        / "profile_photos"
    )

    upload_folder.mkdir(parents=True, exist_ok=True)

    try:
        # Première vérification du contenu réel de l'image.
        file.stream.seek(0)

        with Image.open(file.stream) as image:
            image.verify()

        # On rouvre l'image après verify().
        file.stream.seek(0)

        with Image.open(file.stream) as image:
            image.load()

            image_format = image.format

            allowed_formats = {
                "JPEG": "jpg",
                "PNG": "png",
                "WEBP": "webp"
            }

            if image_format not in allowed_formats:
                raise ValueError("Format d'image non autorisé.")

            # Limiter les dimensions pour éviter les images démesurées.
            width, height = image.size

            if width > 4096 or height > 4096 or width * height > 16_000_000:
                raise ValueError("Les dimensions de l'image sont trop grandes.")

            extension = allowed_formats[image_format]
            filename = f"{uuid4().hex}.{extension}"

            destination = upload_folder / filename

            # Réenregistrer l'image après vérification.
            if image_format == "JPEG":
                image = image.convert("RGB")
                image.save(destination, format="JPEG", quality=85, optimize=True)

            elif image_format == "PNG":
                image.save(destination, format="PNG", optimize=True)

            elif image_format == "WEBP":
                image.save(destination, format="WEBP", quality=85)

            return filename

    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ValueError("Le fichier envoyé n'est pas une image valide.")



#register
@auth.route("/register", methods=["GET", "POST"])
def register():

    form = RegistrationForm()

    if form.validate_on_submit():

        saved_filename = None

        try:
            # Sauvegarde facultative de la photo.
            if form.profile_image.data:
                saved_filename = save_profile_image(
                    form.profile_image.data
                )

            # Création du nouvel utilisateur.
            user = User(
                username=form.username.data.strip(),
                email=form.email.data.strip().lower(),
                password_hash=generate_password_hash(
                    form.password.data
                ),
                profile_image=saved_filename
            )

            db.session.add(user)
            db.session.commit()

            flash("Votre compte a été créé avec succès !", "success")

            return redirect(url_for("auth.register"))

        except ValueError as error:
            db.session.rollback()

            # Supprimer la photo si elle a été enregistrée
            # mais que l'inscription a échoué.
            if saved_filename:
                image_path = (
                    Path(current_app.instance_path)
                    / "uploads"
                    / "profile_photos"
                    / saved_filename
                )

                image_path.unlink(missing_ok=True)

            flash(str(error), "danger")

        except Exception:
            db.session.rollback()

            if saved_filename:
                image_path = (
                    Path(current_app.instance_path)
                    / "uploads"
                    / "profile_photos"
                    / saved_filename
                )

                image_path.unlink(missing_ok=True)

            current_app.logger.exception(
                "Erreur lors de la création du compte."
            )

            flash(
                "Une erreur est survenue. Veuillez réessayer.",
                "danger"
            )

    return render_template("register.html", form=form)


#login
@auth.route("/login", methods=["GET", "POST"])
def login():

    # Si l'utilisateur est déjà connecté,
    # on l'envoie directement vers son dashboard.
    if current_user.is_authenticated:
        return redirect(url_for("auth.dashboard"))

    form = LoginForm()

    if form.validate_on_submit():

        identity = form.identity.data.strip()

        # Recherche par courriel ou nom d'utilisateur
        user = User.query.filter(
            (User.email == identity.lower()) |
            (User.username == identity)
        ).first()

        # Vérification du mot de passe
        if user and check_password_hash(
            user.password_hash,
            form.password.data
        ):

            # Ouverture de la session utilisateur
            login_user(user)

            flash(
                f"Bienvenue {user.username} !",
                "success"
            )

            return redirect(url_for("auth.dashboard"))

        flash(
            "Courriel/pseudo ou mot de passe incorrect.",
            "danger"
        )

    return render_template("login.html", form=form)  
    
