from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = os.urandom(32).hex()
socketio = SocketIO(
    app,
    cors_allowed_origins='*',
    async_mode='threading',
    ping_timeout=60,
    ping_interval=25,
    logger=False,
    engineio_logger=False
)

connected_users = {}  # sid -> { nickname, publicKeyJwk }

@app.route('/')
def index():
    return render_template('index.html')

@socketio.on('connect')
def on_connect():
    pass

@socketio.on('disconnect')
def on_disconnect():
    sid  = request.sid
    user = connected_users.pop(sid, None)
    if user:
        print(f"[-] {user['nickname']} disconnected. Keys wiped.")
        emit('user_left',    {'nickname': user['nickname']}, broadcast=True)
        emit('online_users', _user_list(), broadcast=True)

@socketio.on('join')
def on_join(data):
    sid      = request.sid
    nickname = data.get('nickname', '').strip()[:20]
    pub_key  = data.get('publicKeyJwk')

    if not nickname or not pub_key:
        emit('error', {'msg': 'Nickname and public key required.'})
        return

    if nickname.lower() in [u['nickname'].lower() for u in connected_users.values()]:
        emit('error', {'msg': f"'{nickname}' is taken. Choose another."})
        return

    connected_users[sid] = {'nickname': nickname, 'publicKeyJwk': pub_key}
    print(f"[+] {nickname} joined. Total: {len(connected_users)}")

    emit('sync_keys',    {'users': _key_map()})
    emit('joined',       {'nickname': nickname})
    emit('user_joined',  {'nickname': nickname, 'publicKeyJwk': pub_key}, broadcast=True, include_self=False)
    emit('online_users', _user_list(), broadcast=True)

@socketio.on('dm')
def on_dm(data):
    sid    = request.sid
    sender = connected_users.get(sid, {}).get('nickname')
    if not sender:
        return

    target_sid = _find_sid(data.get('to', ''))
    if not target_sid:
        emit('error', {'msg': f"'{data.get('to')}' is offline."})
        return

    emit('dm', {
        'from':          sender,
        'encKeyB64':     data.get('encKeyB64'),
        'nonceB64':      data.get('nonceB64'),
        'ciphertextB64': data.get('ciphertextB64'),
        'hashB64':       data.get('hashB64'),
        'ts':            data.get('ts')
    }, to=target_sid)

def _user_list():
    return {'users': [u['nickname'] for u in connected_users.values()]}

def _key_map():
    return {u['nickname']: u['publicKeyJwk'] for u in connected_users.values()}

def _find_sid(nickname):
    for sid, u in connected_users.items():
        if u['nickname'].lower() == nickname.lower():
            return sid
    return None

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    print("=" * 52)
    print("  SecureChat — Zero-Knowledge Ephemeral Server")
    print("=" * 52)
    print(f"\n  http://0.0.0.0:{port}")
    print("  Crypto  : RSA-OAEP-2048 + AES-256-GCM + SHA-256")
    print("  Storage : None. RAM only. Wiped on disconnect.\n")
    socketio.run(app, host='0.0.0.0', port=port, debug=False)
