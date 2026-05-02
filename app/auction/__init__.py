from flask import Blueprint

auction = Blueprint('auction', __name__)

from app.auction import routes
