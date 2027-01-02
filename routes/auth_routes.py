
from pathlib import Path
from uuid import uuid4
from extensions import db
from models.user import User
from models.destination import Destination
from models.user_trip import UserTrip
from forms.auth_forms import EditDestinationForm
from functools import wraps
from sqlalchemy.orm import joinedload
from sqlalchemy.exc import IntegrityError
from services.destination_normalizer import build_destination_key, format_location_name
from services.destination_permissions import can_edit_destination
from services.destination_service import ensure_destination_coordinates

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
    UserTripForm,
    EditTripForm
)


auth = Blueprint("auth", __name__)

def admin_required(view):
    """
    Restrict access to administrators only.
    """

    @wraps(view)
    def wrapped_view(*args, **kwargs):

        if not current_user.is_authenticated:
            return redirect(url_for("auth.login"))

        if not current_user.is_admin:
            abort(403)

        return view(*args, **kwargs)

    return wrapped_view


# Admin moderation
@auth.route("/admin/moderation")
@login_required
@admin_required
def admin_moderation():

    # Retrieve destinations awaiting moderation.
    pending_destinations = Destination.query.filter_by(
        status="pending"
    ).order_by(
        Destination.id.desc()
    ).all()

    # Retrieve published community experiences.
    trips = UserTrip.query.options(
        joinedload(UserTrip.user),
        joinedload(UserTrip.destination)
    ).filter_by(
        status="visited"
    ).order_by(
        UserTrip.created_at.desc()
    ).all()

    return render_template(
        "admin_moderation.html",
        pending_destinations=pending_destinations,
        trips=trips,
        logout_form=LogoutForm()
    )



# Approve a destination
@auth.route(
    "/admin/destinations/<int:destination_id>/approve",
    methods=["POST"]
)
@login_required
@admin_required
def approve_destination(destination_id):

    destination = db.session.get(
        Destination,
        destination_id
    )

    if not destination:
        abort(404)

    destination.status = "approved"

    db.session.commit()

    flash(
        f"{destination.city}, {destination.country} has been approved.",
        "success"
    )

    return redirect(url_for("auth.admin_moderation"))


# Reject a destination
@auth.route(
    "/admin/destinations/<int:destination_id>/reject",
    methods=["POST"]
)
@login_required
@admin_required
def reject_destination(destination_id):

    destination = db.session.get(
        Destination,
        destination_id
    )

    if not destination:
        abort(404)

    destination.status = "rejected"

    db.session.commit()

    flash(
        f"{destination.city}, {destination.country} has been rejected.",
        "warning"
    )

    return redirect(url_for("auth.admin_moderation"))


#dashboard
@auth.route("/dashboard")
@login_required
def dashboard():

    logout_form = LogoutForm()

    # Count destinations created by the current user.
    destination_count = Destination.query.filter_by(
        created_by_id=current_user.id
    ).count()

    return render_template(
        "dashboard.html",
        logout_form=logout_form,
        destination_count=destination_count
    )


#my destinations
@auth.route("/my-destinations")
@login_required
def my_destinations():

    # Retrieve destinations created by the current user.
    destinations = Destination.query.filter_by(
        created_by_id=current_user.id
    ).order_by(
        Destination.city.asc()
    ).all()

    # Determine editing permissions for each destination.
    edit_permissions = {
        destination.id: can_edit_destination(
            destination,
            current_user
        )
        for destination in destinations
    }

    return render_template(
        "my_destinations.html",
        destinations=destinations,
        edit_permissions=edit_permissions
    )


#add a trip
@auth.route("/trips/add", methods=["GET", "POST"])
@login_required
def add_trip():

    form = UserTripForm()

    # Load existing destinations from PostgreSQL.
    destinations = Destination.query.filter_by(
        status="approved"
    ).order_by(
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

                # Format names for display.
                city = format_location_name(form.new_city.data)
                country = format_location_name(form.new_country.data)

                # Generate a normalized key for duplicate detection.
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
                        category="Other",
                        created_by_id=current_user.id,
                        status="pending"
                    )

                    db.session.add(destination)

                    # Insert destination before creating the trip.
                    db.session.flush()

            # Automatically retrieve missing GPS coordinates.
            # This works for existing, reused and newly created destinations.
            ensure_destination_coordinates(destination)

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


# Edit a trip
@auth.route("/trips/<int:trip_id>/edit", methods=["GET", "POST"])
@login_required
def edit_trip(trip_id):

    # Retrieve only a trip belonging to the logged-in user.
    trip = UserTrip.query.filter_by(
        id=trip_id,
        user_id=current_user.id
    ).first_or_404()

    form = EditTripForm()

    # Load available destinations.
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

    # Prepopulate the form when opening the edit page.
    if request.method == "GET":

        form.destination_id.data = trip.destination_id
        form.status.data = trip.status
        form.travel_date.data = trip.travel_date
        form.rating.data = trip.rating
        form.comment.data = trip.comment

    if form.validate_on_submit():

        # Verify that the selected destination exists.
        destination = db.session.get(
            Destination,
            form.destination_id.data
        )

        if not destination:

            form.destination_id.errors.append(
                "The selected destination does not exist."
            )

            return render_template(
                "edit_trip.html",
                form=form,
                trip=trip
            )

        old_photo = trip.photo_filename
        new_photo = None

        try:

            # Save the new photo if one was uploaded.
            if form.photo.data and form.photo.data.filename:

                new_photo = save_trip_image(
                    form.photo.data
                )

            # Update trip information.
            trip.destination_id = destination.id
            trip.status = form.status.data
            trip.travel_date = form.travel_date.data
            trip.rating = form.rating.data

            trip.comment = (
                (form.comment.data or "").strip() or None
            )

            # A newly uploaded photo takes priority
            # over the remove-photo checkbox.
            if new_photo:

                trip.photo_filename = new_photo

            elif form.remove_photo.data:

                trip.photo_filename = None

            # Save changes in PostgreSQL.
            db.session.commit()

            # Delete the old photo only after successful commit.
            if old_photo and (
                new_photo or form.remove_photo.data
            ):

                delete_trip_image(old_photo)

            flash(
                "Your trip has been updated successfully!",
                "success"
            )

            return redirect(
                url_for("auth.my_trips")
            )

        except ValueError as error:

            db.session.rollback()

            # Remove the new file if database update failed.
            if new_photo:
                delete_trip_image(new_photo)

            flash(str(error), "danger")

        except Exception:

            db.session.rollback()

            # Clean up the new photo if the operation failed.
            if new_photo:
                delete_trip_image(new_photo)

            current_app.logger.exception(
                "Error while updating trip %s.",
                trip_id
            )

            flash(
                "An error occurred while updating your trip.",
                "danger"
            )

    return render_template(
        "edit_trip.html",
        form=form,
        trip=trip
    )


# Delete a trip
@auth.route(
    "/trips/<int:trip_id>/delete",
    methods=["POST"]
)
@login_required
def delete_trip(trip_id):

    # Retrieve only a trip belonging to the logged-in user.
    trip = UserTrip.query.filter_by(
        id=trip_id,
        user_id=current_user.id
    ).first_or_404()

    # Keep the photo filename before deleting the database record.
    photo_filename = trip.photo_filename

    try:

        # Delete the trip from PostgreSQL.
        db.session.delete(trip)
        db.session.commit()

        # Delete the associated photo only after successful commit.
        if photo_filename:
            delete_trip_image(photo_filename)

        flash(
            "Your trip has been deleted successfully!",
            "success"
        )

    except Exception:

        db.session.rollback()

        current_app.logger.exception(
            "Error while deleting trip %s.",
            trip_id
        )

        flash(
            "An error occurred while deleting your trip.",
            "danger"
        )

    return redirect(
        url_for("auth.my_trips")
    )



# Edit destination
@auth.route(
    "/destinations/<int:destination_id>/edit",
    methods=["GET", "POST"]
)
@login_required
def edit_destination(destination_id):

    # Retrieve destination.
    destination = db.session.get(
        Destination,
        destination_id
    )

    if destination is None:
        abort(404)

    # Verify creator/admin permissions.
    if not can_edit_destination(destination, current_user):
        abort(403)

    form = EditDestinationForm()

    # Prepopulate form on GET.
    if request.method == "GET":

        form.description.data = destination.description
        form.category.data = destination.category
        form.popularity.data = destination.popularity or ""
        form.price.data = destination.price

    if form.validate_on_submit():

        is_creator = destination.created_by_id == current_user.id

        old_filename = destination.image_filename
        new_filename = None

        try:

            # Save new image if provided.
            # Only the destination creator can upload a new image.
            if is_creator and (
                form.image_file.data
                and form.image_file.data.filename
            ):

                new_filename = save_destination_image(
                form.image_file.data
            )

            # Update general destination information.
            destination.description = (
                (form.description.data or "").strip() or None
            )

            destination.category = form.category.data.strip()

            destination.popularity = form.popularity.data or None

            destination.price = form.price.data

            # New image takes priority over remove checkbox.
            if new_filename:

                destination.image_filename = new_filename

            elif is_creator and form.remove_image.data:

                destination.image_filename = None
                destination.image = None

            # Save changes.
            db.session.commit()

            # Delete previous uploaded image only after commit.
            if old_filename and (
                new_filename or form.remove_image.data
            ):

                delete_destination_image(old_filename)

            flash(
                "Destination updated successfully!",
                "success"
            )

            return redirect(
                url_for(
                    "show_destination",
                    destination_id=destination.id
                )
            )

        except ValueError as error:

            db.session.rollback()

            if new_filename:
                delete_destination_image(new_filename)

            flash(str(error), "danger")

        except Exception:

            db.session.rollback()

            if new_filename:
                delete_destination_image(new_filename)

            current_app.logger.exception(
                "Error while updating destination %s.",
                destination_id
            )

            flash(
                "An error occurred while updating the destination.",
                "danger"
            )

    return render_template(
        "edit_destination.html",
        form=form,
        destination=destination
    )


#edit profile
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


# trip-image
@auth.route("/trip-image/<int:trip_id>")
def trip_image(trip_id):

    trip = db.session.get(UserTrip, trip_id)

    if not trip or not trip.photo_filename:
        abort(404)

    # Check whether the current user owns this trip.
    is_owner = (
        current_user.is_authenticated
        and trip.user_id == current_user.id
    )

    # Check whether the current user is an administrator.
    is_admin = (
        current_user.is_authenticated
        and current_user.is_admin
    )

    # A visited trip is public only when its destination
    # has been approved by an administrator.
    is_public = (
        trip.status == "visited"
        and trip.destination is not None
        and trip.destination.status == "approved"
    )

    # Private photos are accessible only to their owner or an admin.
    if not is_public and not is_owner and not is_admin:
        abort(404)

    upload_folder = (
        Path(current_app.instance_path)
        / "uploads"
        / "trip_photos"
    )

    return send_from_directory(
        upload_folder,
        trip.photo_filename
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


# save_trip_image
def save_trip_image(file):
    """
    Validate and save a personal trip photo.
    Returns the generated filename.
    """

    if not file or not file.filename:
        return None

    # Dedicated folder for trip photos.
    upload_folder = (
        Path(current_app.instance_path)
        / "uploads"
        / "trip_photos"
    )

    upload_folder.mkdir(parents=True, exist_ok=True)

    try:
        # Verify the actual image content.
        file.stream.seek(0)

        with Image.open(file.stream) as image:
            image.verify()

        # Reopen the image after verification.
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
                raise ValueError(
                    "Unsupported image format. "
                    "Use JPEG, PNG or WEBP."
                )

            # Limit image dimensions.
            width, height = image.size

            if (
                width > 4096
                or height > 4096
                or width * height > 16_000_000
            ):
                raise ValueError(
                    "The image dimensions are too large."
                )

            extension = allowed_formats[image_format]

            filename = f"{uuid4().hex}.{extension}"

            destination = upload_folder / filename

            # Re-encode the image after validation.
            if image_format == "JPEG":

                image = image.convert("RGB")

                image.save(
                    destination,
                    format="JPEG",
                    quality=85,
                    optimize=True
                )

            elif image_format == "PNG":

                image.save(
                    destination,
                    format="PNG",
                    optimize=True
                )

            elif image_format == "WEBP":

                image.save(
                    destination,
                    format="WEBP",
                    quality=85
                )

            return filename

    except ValueError:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError
    ):
        raise ValueError(
            "The uploaded file is not a valid image."
        )


# delete_trip_image
def delete_trip_image(filename):
    """
    Safely delete a previously stored trip photo.
    """

    if not filename:
        return

    # Only allow a filename, never a user-supplied path.
    if Path(filename).name != filename:
        current_app.logger.warning(
            "Invalid trip photo filename."
        )
        return

    image_path = (
        Path(current_app.instance_path)
        / "uploads"
        / "trip_photos"
        / filename
    )

    try:
        image_path.unlink(missing_ok=True)

    except OSError:
        current_app.logger.exception(
            "Unable to delete trip photo: %s",
            filename
        )


# save_destination_image
def save_destination_image(file):
    """
    Validate and save a general destination image.
    Returns the generated filename.
    """

    if not file or not file.filename:
        return None

    upload_folder = (
        Path(current_app.instance_path)
        / "uploads"
        / "destination_photos"
    )

    upload_folder.mkdir(parents=True, exist_ok=True)

    try:
        # Verify the real image content.
        file.stream.seek(0)

        with Image.open(file.stream) as image:
            image.verify()

        # Reopen image after verification.
        file.stream.seek(0)

        with Image.open(file.stream) as image:

            width, height = image.size

            if (
                width > 4096
                or height > 4096
                or width * height > 16_000_000
            ):
                raise ValueError(
                    "Image dimensions are too large."
                )

            image.load()

            allowed_formats = {
                "JPEG": "jpg",
                "PNG": "png",
                "WEBP": "webp"
            }

            image_format = image.format

            if image_format not in allowed_formats:
                raise ValueError(
                    "Unsupported image format. "
                    "Use JPEG, PNG or WEBP."
                )

            extension = allowed_formats[image_format]

            filename = f"{uuid4().hex}.{extension}"

            destination = upload_folder / filename

            if image_format == "JPEG":

                image = image.convert("RGB")

                image.save(
                    destination,
                    format="JPEG",
                    quality=85,
                    optimize=True
                )

            elif image_format == "PNG":

                image.save(
                    destination,
                    format="PNG",
                    optimize=True
                )

            elif image_format == "WEBP":

                image.save(
                    destination,
                    format="WEBP",
                    quality=85
                )

            return filename

    except ValueError:
        raise

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError
    ):
        raise ValueError(
            "The uploaded file is not a valid image."
        )



# delete_destination_image
def delete_destination_image(filename):
    """
    Safely delete a stored destination image.
    """

    if not filename:
        return

    # Prevent path traversal.
    if Path(filename).name != filename:
        current_app.logger.warning(
            "Invalid destination image filename."
        )
        return

    image_path = (
        Path(current_app.instance_path)
        / "uploads"
        / "destination_photos"
        / filename
    )

    try:
        image_path.unlink(missing_ok=True)

    except OSError:
        current_app.logger.exception(
            "Unable to delete destination image: %s",
            filename
        )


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
    
