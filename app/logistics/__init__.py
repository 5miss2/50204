from flask import Blueprint

logistics = Blueprint('logistics', __name__)

from app.logistics import routes
