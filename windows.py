import ctypes
import io
import json
import os
from pathlib import Path
import sys
import threading
import urllib.error
import urllib.request
import uuid
BASE = Path(os.environ.get('APPDATA', Path.home() / '.config')) / 'telegram-screenshot'
CONFIG = BASE / 'config.json'
LOG = BASE / 'errors.log'

def load():
    return json.loads(CONFIG.read_text(encoding='utf-8'))

def save(config):
    BASE.mkdir(parents=True, exist_ok=True)
    if os.name != 'nt':
        os.chmod(BASE, 448)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 384)
    with os.fdopen(fd, 'w', encoding='utf-8') as f:
        json.dump(config, f, ensure_ascii=False, indent=2)

def api(token, method, values=None, image=None):
    url = 'https://api.telegram.org/bot' + token + '/' + method
    if image is None:
        body = json.dumps(values or {}).encode()
        content_type = 'application/json'
    else:
        boundary = '----Screenshot' + uuid.uuid4().hex
        chunks = []
        for k, v in (values or {}).items():
            chunks.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        chunks.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="photo"; filename="screenshot"\r\nContent-Type: application/octet-stream\r\n\r\n'.encode(), image, f'\r\n--{boundary}--\r\n'.encode()])
        body = b''.join(chunks)
        content_type = 'multipart/form-data; boundary=' + boundary
    req = urllib.request.Request(url, data=body, headers={'Content-Type': content_type})
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.load(response)
    except urllib.error.HTTPError as e:
        try:
            description = json.load(e).get('description', 'HTTP error')
        except Exception:
            description = 'HTTP error'
        raise RuntimeError(f'Telegram: {description}') from None
    except urllib.error.URLError:
        raise RuntimeError('Не удалось подключиться к Telegram') from None
    if not result.get('ok'):
        raise RuntimeError('Telegram: ' + result.get('description', 'ошибка'))
    return result['result']

def checked_group(token, chat_id):
    chat = api(token, 'getChat', {'chat_id': chat_id})
    if chat.get('type') not in ('group', 'supergroup'):
        raise RuntimeError('Разрешены только группы и супергруппы')
    me = api(token, 'getMe')
    member = api(token, 'getChatMember', {'chat_id': chat['id'], 'user_id': me['id']})
    if member.get('status') not in ('member', 'administrator', 'creator', 'restricted') or (member.get('status') == 'restricted' and (not member.get('is_member'))):
        raise RuntimeError('Бот не состоит в этой группе')
    return chat

def setup():
    from getpass import getpass
    token = getpass('Токен бота: ').strip()
    api(token, 'getMe')
    save({'token': token, 'groups': []})
    print('Токен сохранён. Теперь добавьте группу командой groups или add ID.')

def groups():
    config = load()
    updates = api(config['token'], 'getUpdates', {'timeout': 0})
    found = {}
    for update in updates:
        for value in update.values():
            if isinstance(value, dict):
                chat = value.get('chat', {})
                if chat.get('type') in ('group', 'supergroup'):
                    found[chat['id']] = chat.get('title', '')
    for chat_id in found:
        try:
            chat = checked_group(config['token'], chat_id)
            if chat['id'] not in config['groups']:
                config['groups'].append(chat['id'])
            print('Добавлена:', chat.get('title', ''), chat['id'])
        except RuntimeError as e:
            print('Пропущена группа:', e)
    save(config)
    if not found:
        print('Новых групп нет. Отправьте боту /start в группе и повторите, либо используйте add ID.')

def add(chat_id):
    config = load()
    chat = checked_group(config['token'], int(chat_id))
    if chat['id'] not in config['groups']:
        config['groups'].append(chat['id'])
        save(config)
    print('Добавлена:', chat.get('title', ''), chat['id'])

def capture():
    from PIL import ImageGrab
    data = io.BytesIO()
    image = ImageGrab.grab(all_screens=False)
    image.save(data, format='PNG', optimize=True)
    if data.tell() > 9_500_000:
        data = io.BytesIO()
        image.convert('RGB').save(data, format='JPEG', quality=90)
    return data.getvalue()

def send():
    config = load()
    if not config['groups']:
        raise RuntimeError('Нет настроенных групп')
    image = capture()
    errors = []
    for group_id in config['groups']:
        try:
            chat = checked_group(config['token'], group_id)
            api(config['token'], 'sendPhoto', {'chat_id': chat['id'], 'disable_notification': 'true'}, image)
        except Exception as e:
            errors.append(f'{group_id}: {type(e).__name__}: {e}')
    if errors:
        raise RuntimeError('; '.join(errors))

def safe_send():
    try:
        send()
    except Exception as e:
        BASE.mkdir(parents=True, exist_ok=True)
        with LOG.open('a', encoding='utf-8') as f:
            f.write(f'{type(e).__name__}: {e}\n')

def windows_listener():
    from ctypes import wintypes
    user32 = ctypes.windll.user32
    BASE.mkdir(parents=True, exist_ok=True)
    status = BASE / 'startup-status.txt'
    if not user32.RegisterHotKey(None, 1, 1 | 2 | 16384, 119):
        status.write_text('Hotkey Ctrl+Alt+F8 is unavailable', encoding='utf-8')
        raise RuntimeError('Ctrl+Alt+F8 is unavailable')
    status.write_text('READY', encoding='utf-8')
    print('Running: Ctrl+Alt+F8')
    try:
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == 786 and msg.wParam == 1:
                threading.Thread(target=safe_send, daemon=True).start()
    finally:
        user32.UnregisterHotKey(None, 1)

def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'send'
    if cmd == 'setup':
        setup()
    elif cmd == 'groups':
        groups()
    elif cmd == 'add' and len(sys.argv) == 3:
        add(sys.argv[2])
    elif cmd == 'send':
        send()
    elif cmd == 'quiet':
        safe_send()
    elif cmd == 'listen' and os.name == 'nt':
        windows_listener()
    else:
        raise RuntimeError('Команды: setup, groups, add ID, send, listen (Windows)')
if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print(f'Ошибка: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(1)
