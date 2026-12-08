from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

# Gestion de la base de données
db = SQLAlchemy()

# Gestion des migrations
migrate = Migrate()