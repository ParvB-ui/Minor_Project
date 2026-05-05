from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_sqlalchemy import SQLAlchemy
import qrcode
import io
import base64
import uuid
from datetime import datetime, date

app = Flask(__name__)
app.config['SECRET_KEY'] = 'smart-queue-secret-key-2024'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///smart_queue.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ─────────────────────────────────────────────
#  MODELS
# ─────────────────────────────────────────────

class Employee(db.Model):
    id            = db.Column(db.Integer, primary_key=True)
    name          = db.Column(db.String(100), nullable=False)
    email         = db.Column(db.String(120), unique=True, nullable=False)
    department    = db.Column(db.String(100))
    employee_code = db.Column(db.String(20), unique=True, nullable=False)
    # 1 = VIP/Manager  |  2 = Senior Staff  |  3 = Regular
    priority_level = db.Column(db.Integer, default=3)
    qr_token      = db.Column(db.String(36), unique=True,
                              default=lambda: str(uuid.uuid4()))
    created_at    = db.Column(db.DateTime, default=datetime.utcnow)

    attendances = db.relationship('Attendance', backref='employee', lazy=True)
    tickets     = db.relationship('Ticket',     backref='employee', lazy=True)

    @property
    def priority_label(self):
        return {1: 'VIP / Manager', 2: 'Senior Staff', 3: 'Regular'}.get(self.priority_level, 'Regular')

    @property
    def priority_badge(self):
        return {1: 'danger', 2: 'warning', 3: 'primary'}.get(self.priority_level, 'primary')


class Attendance(db.Model):
    id             = db.Column(db.Integer, primary_key=True)
    employee_id    = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    check_in_time  = db.Column(db.DateTime, default=datetime.utcnow)
    check_out_time = db.Column(db.DateTime)
    work_date      = db.Column(db.Date, default=date.today)


class Ticket(db.Model):
    id                    = db.Column(db.Integer, primary_key=True)
    employee_id           = db.Column(db.Integer, db.ForeignKey('employee.id'), nullable=False)
    title                 = db.Column(db.String(200), nullable=False)
    description           = db.Column(db.Text)
    category              = db.Column(db.String(50))   # IT | HR | Facility | Other
    priority              = db.Column(db.Integer)       # mirrors employee priority
    status                = db.Column(db.String(20), default='pending')  # pending | in_progress | resolved
    queue_position        = db.Column(db.Integer)
    estimated_wait_minutes = db.Column(db.Float)
    created_at            = db.Column(db.DateTime, default=datetime.utcnow)
    resolved_at           = db.Column(db.DateTime)

    @property
    def status_badge(self):
        return {'pending': 'warning', 'in_progress': 'info', 'resolved': 'success'}.get(self.status, 'secondary')

    @property
    def status_label(self):
        return {'pending': 'Pending', 'in_progress': 'In Progress', 'resolved': 'Resolved'}.get(self.status, self.status)


# ─────────────────────────────────────────────
#  QUEUE LOGIC
# ─────────────────────────────────────────────

AVG_SERVICE_MINUTES = 5   # rolling default; good enough for demo

def recalculate_queue():
    """Sort pending tickets by priority then arrival, assign positions & wait times."""
    pending = Ticket.query.filter_by(status='pending').order_by(
        Ticket.priority.asc(),     # lower number = higher priority
        Ticket.created_at.asc()
    ).all()
    for i, t in enumerate(pending):
        t.queue_position         = i + 1
        t.estimated_wait_minutes = round((i + 1) * AVG_SERVICE_MINUTES, 1)
    db.session.commit()
    return pending


# ─────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────

def generate_qr_b64(data: str) -> str:
    qr = qrcode.QRCode(version=1, box_size=10, border=4)
    qr.add_data(data)
    qr.make(fit=True)
    img = qr.make_image(fill_color='black', back_color='white')
    buf = io.BytesIO()
    img.save(buf, format='PNG')
    return base64.b64encode(buf.getvalue()).decode()


# ─────────────────────────────────────────────
#  ROUTES – Public
# ─────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html',
        total_employees  = Employee.query.count(),
        today_attendance = Attendance.query.filter_by(work_date=date.today()).count(),
        pending_tickets  = Ticket.query.filter_by(status='pending').count(),
        resolved_today   = Ticket.query.filter(
                               Ticket.status == 'resolved',
                               db.func.date(Ticket.resolved_at) == date.today()
                           ).count()
    )


# ── Employee Registration ──────────────────────────────────────

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name          = request.form.get('name', '').strip()
        email         = request.form.get('email', '').strip()
        department    = request.form.get('department', '').strip()
        employee_code = request.form.get('employee_code', '').strip()
        priority_level = int(request.form.get('priority_level', 3))

        if Employee.query.filter_by(email=email).first():
            flash('This email is already registered.', 'danger')
            return redirect(url_for('register'))
        if Employee.query.filter_by(employee_code=employee_code).first():
            flash('This employee code is already taken.', 'danger')
            return redirect(url_for('register'))

        emp = Employee(name=name, email=email, department=department,
                       employee_code=employee_code, priority_level=priority_level)
        db.session.add(emp)
        db.session.commit()

        flash(f'Employee {name} registered! Here is their ID card.', 'success')
        return redirect(url_for('employee_card', token=emp.qr_token))

    return render_template('register.html')


# ── Employee ID Card + QR ──────────────────────────────────────

@app.route('/employee/<token>')
def employee_card(token):
    emp = Employee.query.filter_by(qr_token=token).first_or_404()
    # attend_url = request.host_url.rstrip('/') + url_for('mark_attendance', token=token)
    attend_url = "http://192.168.1.6:5000/" + url_for('mark_attendance', token=token)
    qr_b64     = generate_qr_b64(attend_url)
    today_att  = Attendance.query.filter_by(employee_id=emp.id, work_date=date.today()).first()
    open_tickets = Ticket.query.filter(
        Ticket.employee_id == emp.id,
        Ticket.status != 'resolved'
    ).order_by(Ticket.created_at.desc()).all()
    return render_template('employee_card.html',
                           employee=emp, qr_b64=qr_b64,
                           today_attendance=today_att,
                           open_tickets=open_tickets)


# ── Attendance via QR Scan ─────────────────────────────────────

@app.route('/attend/<token>')
def mark_attendance(token):
    emp   = Employee.query.filter_by(qr_token=token).first_or_404()
    today = date.today()
    rec   = Attendance.query.filter_by(employee_id=emp.id, work_date=today).first()

    if rec:
        if not rec.check_out_time:
            rec.check_out_time = datetime.utcnow()
            db.session.commit()
            action  = 'checkout'
            message = f'Check-out recorded for <strong>{emp.name}</strong>.'
        else:
            action  = 'done'
            message = f'<strong>{emp.name}</strong> has already completed attendance for today.'
    else:
        db.session.add(Attendance(employee_id=emp.id, work_date=today))
        db.session.commit()
        action  = 'checkin'
        message = f'Check-in recorded for <strong>{emp.name}</strong>. Welcome!'

    return render_template('attend_confirm.html',
                           employee=emp, message=message, action=action,
                           now=datetime.now().strftime('%I:%M %p'))


# ── Raise a Ticket ─────────────────────────────────────────────

@app.route('/ticket/new', methods=['GET', 'POST'])
def new_ticket():
    if request.method == 'POST':
        emp_code = request.form.get('employee_code', '').strip()
        emp      = Employee.query.filter_by(employee_code=emp_code).first()

        if not emp:
            flash('Employee code not found. Please check and try again.', 'danger')
            return redirect(url_for('new_ticket'))

        ticket = Ticket(
            employee_id = emp.id,
            title       = request.form.get('title', '').strip(),
            description = request.form.get('description', '').strip(),
            category    = request.form.get('category', 'Other'),
            priority    = emp.priority_level
        )
        db.session.add(ticket)
        db.session.commit()
        recalculate_queue()
        db.session.refresh(ticket)

        flash(f'Ticket #{ticket.id} raised! Your queue position: #{ticket.queue_position}', 'success')
        return redirect(url_for('ticket_status', ticket_id=ticket.id))

    return render_template('new_ticket.html')


# ── Ticket Status ──────────────────────────────────────────────

@app.route('/ticket/<int:ticket_id>')
def ticket_status(ticket_id):
    ticket = Ticket.query.get_or_404(ticket_id)
    recalculate_queue()
    db.session.refresh(ticket)
    return render_template('ticket_status.html', ticket=ticket)


# ── Live Queue Board ───────────────────────────────────────────

@app.route('/queue')
def queue_view():
    recalculate_queue()
    pending     = Ticket.query.filter_by(status='pending').order_by(
                      Ticket.priority.asc(), Ticket.created_at.asc()).all()
    in_progress = Ticket.query.filter_by(status='in_progress').all()
    return render_template('queue.html', pending=pending, in_progress=in_progress)


# ── Admin Dashboard ────────────────────────────────────────────

@app.route('/admin')
def admin():
    tickets          = Ticket.query.order_by(Ticket.created_at.desc()).all()
    today_attendance = Attendance.query.filter_by(work_date=date.today()).all()
    employees        = Employee.query.order_by(Employee.name).all()
    recalculate_queue()
    return render_template('admin.html',
                           tickets=tickets,
                           today_attendance=today_attendance,
                           employees=employees)


@app.route('/admin/ticket/<int:ticket_id>/update', methods=['POST'])
def update_ticket(ticket_id):
    ticket        = Ticket.query.get_or_404(ticket_id)
    ticket.status = request.form.get('status')
    if ticket.status == 'resolved':
        ticket.resolved_at = datetime.utcnow()
    db.session.commit()
    recalculate_queue()
    flash(f'Ticket #{ticket_id} updated to "{ticket.status_label}".', 'success')
    return redirect(url_for('admin'))


# ── JSON API for live queue updates ───────────────────────────

@app.route('/api/queue')
def api_queue():
    recalculate_queue()
    pending = Ticket.query.filter_by(status='pending').order_by(
        Ticket.priority.asc(), Ticket.created_at.asc()).all()
    return jsonify([{
        'id':           t.id,
        'title':        t.title,
        'employee':     t.employee.name,
        'department':   t.employee.department,
        'priority':     t.priority,
        'position':     t.queue_position,
        'wait_minutes': t.estimated_wait_minutes,
        'category':     t.category
    } for t in pending])


# ─────────────────────────────────────────────
#  BOOTSTRAP
# ─────────────────────────────────────────────

if __name__ == '__main__':
    with app.app_context():
        db.create_all()
    app.run(debug=True, host='0.0.0.0', port=5000)
