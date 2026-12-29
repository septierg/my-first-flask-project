from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect

# Gestion de la protection CSRF
csrf = CSRFProtect()

# Gestion de la base de données
db = SQLAlchemy()

# Gestion des migrations
migrate = Migrate()


login_manager = LoginManager()

login_manager.login_view = "auth.login"
login_manager.login_message = "Veuillez vous connecter pour accéder à cette page."
login_manager.login_message_category = "info"
