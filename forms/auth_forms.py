
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, FileField, SelectField, DateField, TextAreaField, FloatField, IntegerField, BooleanField
from wtforms.validators import (
    DataRequired,
    Length,
    Email,
    EqualTo,
    ValidationError,
    InputRequired,
    Optional,
    NumberRange,
)
from flask_wtf.file import FileAllowed
from flask_login import current_user
from models.user import User


class RegistrationForm(FlaskForm):

    username = StringField(
        "Nom d'utilisateur",
        validators=[
            DataRequired(message="Le pseudo est obligatoire."),
            Length(min=3, max=80)
        ]
    )

    email = StringField(
        "Adresse courriel",
        validators=[
            DataRequired(message="Le courriel est obligatoire."),
            Email(message="Veuillez entrer une adresse courriel valide."),
            Length(max=120)
        ]
    )

    password = PasswordField(
        "Mot de passe",
        validators=[
            DataRequired(message="Le mot de passe est obligatoire."),
            Length(min=8, max=128)
        ]
    )

    confirm_password = PasswordField(
        "Confirmer le mot de passe",
        validators=[
            DataRequired(message="Veuillez confirmer votre mot de passe."),
            EqualTo("password", message="Les mots de passe ne correspondent pas.")
        ]
    )

    profile_image = FileField(
        "Photo de profil (facultative)",
        validators=[
            FileAllowed(
                ["jpg", "jpeg", "png", "webp"],
                "Formats autorisés : JPG, JPEG, PNG et WEBP."
            )
        ]
    )

    submit = SubmitField("Créer mon compte")

    def validate_username(self, field):
        if User.query.filter_by(username=field.data).first():
            raise ValidationError("Ce pseudo est déjà utilisé.")

    def validate_email(self, field):
        email = field.data.strip().lower()

        if User.query.filter_by(email=email).first():
            raise ValidationError("Cette adresse courriel est déjà utilisée.")


class LoginForm(FlaskForm):

    identity = StringField(
        "Courriel ou nom d'utilisateur",
        validators=[
            DataRequired(message="Veuillez entrer votre courriel ou pseudo."),
            Length(max=120)
        ]
    )

    password = PasswordField(
        "Mot de passe",
        validators=[
            DataRequired(message="Veuillez entrer votre mot de passe.")
        ]
    )

    submit = SubmitField("Se connecter")

class LogoutForm(FlaskForm):
    submit = SubmitField("Log out")

class EditProfileForm(FlaskForm):

    username = StringField(
        "Nom d'utilisateur",
        validators=[
            DataRequired(message="Le pseudo est obligatoire."),
            Length(min=3, max=80)
        ]
    )

    email = StringField(
        "Adresse courriel",
        validators=[
            DataRequired(message="Le courriel est obligatoire."),
            Email(message="Veuillez entrer une adresse courriel valide."),
            Length(max=120)
        ]
    )

    profile_image = FileField(
        "Nouvelle photo de profil",
        validators=[
            FileAllowed(
                ["jpg", "jpeg", "png", "webp"],
                "Formats autorisés : JPG, JPEG, PNG et WEBP."
            )
        ]
    )

    submit = SubmitField("Enregistrer les modifications")

    def validate_username(self, field):

        username = field.data.strip()

        existing_user = User.query.filter(
            User.username == username,
            User.id != current_user.id
        ).first()

        if existing_user:
            raise ValidationError("Ce pseudo est déjà utilisé.")

    def validate_email(self, field):

        email = field.data.strip().lower()

        existing_user = User.query.filter(
            User.email == email,
            User.id != current_user.id
        ).first()

        if existing_user:
            raise ValidationError(
                "Cette adresse courriel est déjà utilisée."
            )

#user trip form
class UserTripForm(FlaskForm):

    # Choose how to provide a destination.
    destination_mode = SelectField(
        "Destination option",
        choices=[
            ("existing", "Choose an existing destination"),
            ("new", "Add a new destination")
        ],
        default="existing",
        validators=[InputRequired()]
    )

    # Existing destination.
    destination_id = SelectField(
        "Select a destination",
        coerce=int,
        choices=[
            (0, "-- Select a destination --")
        ]
    )

    # New destination.
    new_city = StringField(
        "City",
        validators=[Length(max=100)]
    )

    new_country = StringField(
        "Country",
        validators=[Length(max=100)]
    )

    # Trip information.
    status = SelectField(
        "Trip status",
        choices=[
            ("planned", "Planned"),
            ("visited", "Visited")
        ],
        validators=[InputRequired()]
    )

    travel_date = DateField(
        "Travel date",
        format="%Y-%m-%d",
        validators=[
            InputRequired(
                message="Please select a travel date."
            )
        ]
    )

    rating = IntegerField(
        "Rating (1 to 5)",
        validators=[
            Optional(),
            NumberRange(
                min=1,
                max=5,
                message="Rating must be between 1 and 5."
            )
        ]
    )

    comment = TextAreaField(
        "Your comment",
        validators=[
            Length(
                max=2000,
                message="Your comment cannot exceed 2000 characters."
            )
        ]
    )

    submit = SubmitField("Save trip")

    # Validate existing destination selection.
    def validate_destination_id(self, field):

        if self.destination_mode.data == "existing":

            if not field.data or field.data <= 0:
                raise ValidationError(
                    "Please select an existing destination."
                )

    # Validate new city.
    def validate_new_city(self, field):

        if self.destination_mode.data == "new":

            if not (field.data or "").strip():
                raise ValidationError(
                    "Please enter a city."
                )

    # Validate new country.
    def validate_new_country(self, field):

        if self.destination_mode.data == "new":

            if not (field.data or "").strip():
                raise ValidationError(
                    "Please enter a country."
                )

    # Validate comment for visited trips.
    def validate_comment(self, field):

        if self.status.data == "visited":

            if not (field.data or "").strip():
                raise ValidationError(
                    "Please add a comment for a visited destination."
                )


#edit trip form
class EditTripForm(FlaskForm):

    # Existing destination.
    destination_id = SelectField(
        "Destination",
        coerce=int,
        validators=[
            InputRequired(),
            NumberRange(
                min=1,
                message="Please select a valid destination."
            )
        ]
    )

    # Trip status.
    status = SelectField(
        "Trip status",
        choices=[
            ("planned", "Planned"),
            ("visited", "Visited")
        ],
        validators=[InputRequired()]
    )

    # Travel date.
    travel_date = DateField(
        "Travel date",
        format="%Y-%m-%d",
        validators=[
            InputRequired(
                message="Please select a travel date."
            )
        ]
    )

    # Personal rating.
    rating = IntegerField(
        "Rating (1 to 5)",
        validators=[
            Optional(),
            NumberRange(
                min=1,
                max=5,
                message="Rating must be between 1 and 5."
            )
        ]
    )

    # Personal travel experience.
    comment = TextAreaField(
        "Your experience",
        validators=[
            Length(
                max=2000,
                message="Your comment cannot exceed 2000 characters."
            )
        ]
    )

    # Optional photo upload.
    photo = FileField(
        "Trip photo",
        validators=[Optional()]
    )

    # Explicitly remove the current photo.
    remove_photo = BooleanField(
        "Remove current photo"
    )

    submit = SubmitField("Save changes")

    def validate_comment(self, field):

        if self.status.data == "visited":

            if not (field.data or "").strip():
                raise ValidationError(
                    "Please add a comment for a visited trip."
                )


# edit destination form
class EditDestinationForm(FlaskForm):

    # General description.
    description = TextAreaField(
        "Destination description",
        validators=[
            Optional(),
            Length(
                max=5000,
                message="Description cannot exceed 5000 characters."
            )
        ]
    )

    # Destination category.
    category = SelectField(
        "Category",
        choices=[
            ("Beach", "Beach"),
            ("Culture", "Culture"),
            ("Adventure", "Adventure"),
            ("City Break", "City Break"),
            ("Nature", "Nature"),
            ("Other", "Other")
        ],
        validators=[InputRequired()]
    )

    # Destination popularity
    popularity = SelectField(
        "Popularity",
        choices=[
            ("", "Not specified"),
            ("Popular", "Popular"),
            ("Trending", "Trending"),
            ("Very popular", "Very popular")
        ],
        validators=[Optional()]
    )

    # Average daily budget.
    price = FloatField(
        "Average daily budget",
        validators=[
            Optional(),
            NumberRange(
                min=0,
                message="Budget cannot be negative."
            )
        ]
    )

    # General destination image.
    image_file = FileField(
        "Destination image",
        validators=[
            Optional(),
            FileAllowed(
                ["jpg", "jpeg", "png", "webp"],
                "Formats autorisés : JPG, JPEG, PNG et WEBP."
            )
        ]
    )

    # Remove existing uploaded image.
    remove_image = BooleanField(
        "Remove current image"
    )

    submit = SubmitField("Save destination")
