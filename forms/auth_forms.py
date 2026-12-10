
from flask_wtf import FlaskForm
from wtforms import StringField, PasswordField, SubmitField, FileField, SelectField, DateField, TextAreaField, IntegerField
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

    destination_id = SelectField(
        "Destination",
        coerce=int,
        validators=[InputRequired(message="Veuillez choisir une destination.")]
    )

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
        validators=[InputRequired(message="Veuillez sélectionner une date.")]
    )

    rating = IntegerField(
        "Rating (1 to 5)",
        validators=[
            Optional(),
            NumberRange(
                min=1,
                max=5,
                message="La note doit être comprise entre 1 et 5."
            )
        ]
    )

    comment = TextAreaField(
        "Your comment",
        validators=[Optional()]
    )

    submit = SubmitField("Save trip")

    def validate_comment(self, field):
        if self.status.data == "visited":
            if not (field.data or "").strip():
                raise ValidationError(
                    "Veuillez ajouter un commentaire pour un voyage visité."
                )
