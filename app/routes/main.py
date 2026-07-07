from flask import render_template
from flask import Blueprint

main_bp = Blueprint("main", __name__)

@main_bp.route("/")
def index():
    return render_template("index.html")

@main_bp.route("/privacy-policy")
def privacy_policy():
    return render_template("privacy_policy.html")

@main_bp.route("/terms-of-use")
def terms_of_use():
    return render_template("terms_of_use.html")