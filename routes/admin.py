from flask import Blueprint, request, redirect
from datetime import datetime
from models import db, Horse, Guide
from scheduler import generate_schedule, recalculate_day

admin_bp = Blueprint('admin', __name__)


@admin_bp.route('/generate_schedule', methods=['POST'])
def generate():
    date = datetime.strptime(request.form['date'], "%Y-%m-%d").date()
    generate_schedule(date)
    return redirect('/admin')


@admin_bp.route('/horse_off/<int:horse_id>')
def horse_off(horse_id):
    horse = Horse.query.get_or_404(horse_id)
    horse.is_available = False
    db.session.commit()

    today = datetime.today().date()
    recalculate_day(today)

    return redirect('/admin')