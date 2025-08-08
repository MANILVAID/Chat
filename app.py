from flask import Flask, render_template, request, redirect, url_for, session, flash
from flask_socketio import SocketIO, emit, join_room, leave_room
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
import os

app = Flask(__name__)
app.secret_key = os.urandom(24).hex()  # Secure random key
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///users.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)
socketio = SocketIO(app, cors_allowed_origins="*")

# User model
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(128), nullable=False)

# Create database
with app.app_context():
    db.create_all()

# Store connected users
connected_users = {}

@app.route('/')
def home():
    if 'user_id' in session:
        user = db.session.get(User, session['user_id'])
        if user:
            return render_template('chat.html', user=user)
        flash('User not found', 'error')
        return redirect(url_for('logout'))
    return redirect(url_for('login'))

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username).first()
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            flash('Login successful!', 'success')
            return redirect(url_for('home'))
        flash('Invalid username or password', 'error')
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if User.query.filter_by(username=username).first():
            flash('Username already exists', 'error')
        else:
            user = User(username=username, password_hash=generate_password_hash(password))
            db.session.add(user)
            db.session.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
    return render_template('register.html')

@app.route('/logout')
def logout():
    user = db.session.get(User, session.get('user_id'))
    if user and user.username in connected_users:
        del connected_users[user.username]
    session.pop('user_id', None)
    flash('Logged out successfully', 'success')
    return redirect(url_for('login'))

# Socket.IO events
@socketio.on('connect')
def handle_connect():
    if 'user_id' in session:
        user = db.session.get(User, session['user_id'])
        if user:
            connected_users[user.username] = request.sid
            emit('user_list', list(connected_users.keys()), broadcast=True)

@socketio.on('disconnect')
def handle_disconnect():
    if 'user_id' in session:
        user = db.session.get(User, session['user_id'])
        if user and user.username in connected_users:
            del connected_users[user.username]
            emit('user_list', list(connected_users.keys()), broadcast=True)

@socketio.on('join')
def on_join(data):
    room = data['room']
    user = db.session.get(User, session.get('user_id'))
    if user:
        join_room(room)
        emit('message', {
            'user': 'System',
            'text': f"{user.username} has joined the room {room}",
            'room': room
        }, room=room)

@socketio.on('leave')
def on_leave(data):
    room = data['room']
    user = db.session.get(User, session.get('user_id'))
    if user:
        leave_room(room)
        emit('message', {
            'user': 'System',
            'text': f"{user.username} has left the room {room}",
            'room': room
        }, room=room)

@socketio.on('message')
def handle_message(data):
    room = data['room']
    user = db.session.get(User, session.get('user_id'))
    if user:
        emit('message', {
            'user': user.username,
            'text': data['text'],
            'room': room
        }, room=room)

if __name__ == '__main__':
    socketio.run(app, debug=True)