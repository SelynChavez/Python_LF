from flask import Blueprint

recibos_bp = Blueprint('recibos', __name__, url_prefix='/recibos')

from . import recibos_routes
from . import recibos_duplicados_routes
