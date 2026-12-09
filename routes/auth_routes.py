
from pathlib import Path
from uuid import uuid4
from extensions import db
from models.user import User

from flask import Blueprint, render_template, redirect, url_for, flash, current_app,  abort, send_from_directory
from flask_login import login_user, logout_user, current_user, login_required

from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image, UnidentifiedImageError

from forms.auth_forms import RegistrationForm, LoginForm, LogoutForm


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
    
