"""Optional push notifications for local tool errors and manual alerts."""
from __future__ import annotations

import json
import logging
import re
import threading
import time

from flask import Blueprint, jsonify, render_template, request

from workspace.accounts.storage import LoginStorageError
from .upstream_notify import assert_safe_url, notify as upstream_notify

STATE_KEY = 'notifications'
MIN_INTERVAL_RANGE = (0, 86400)
PHONE_RE = re.compile(r'(?<!\d)1\d{10}(?!\d)')
SECRET_RE = re.compile(r'(?i)(token|key|secret|password)=([^&\s]+)')
SERVERCHAN_RE = re.compile(r'^[A-Za-z0-9]{4,64}$')
PUSHPLUS_RE = re.compile(r'^[0-9a-fA-F]{32}$')
DEFAULT_SETTINGS = {
    'enabled': False,
    'min_interval': 600,
    'channels': {'bark': '', 'serverchan': '', 'pushplus': ''},
}


def _redact(text):
    text = PHONE_RE.sub('1**********', str(text))
    return SECRET_RE.sub(lambda match: match.group(1) + '=***', text)


def _mask(value):
    if not value:
        return ''
    text = str(value)
    return text[:4] + '…' + text[-4:] if len(text) > 10 else '***'


class NotificationSettings:
    def __init__(self, storage):
        self.storage = storage
        self.lock = threading.RLock()
        self.data = self._load()

    def _load(self):
        data = json.loads(json.dumps(DEFAULT_SETTINGS))
        try:
            saved = self.storage.load_activity_data(STATE_KEY) if self.storage is not None else None
        except LoginStorageError:
            saved = None
        if not isinstance(saved, dict):
            return data
        data['enabled'] = bool(saved.get('enabled', False))
        interval = saved.get('min_interval', DEFAULT_SETTINGS['min_interval'])
        if isinstance(interval, int) and MIN_INTERVAL_RANGE[0] <= interval <= MIN_INTERVAL_RANGE[1]:
            data['min_interval'] = interval
        channels = saved.get('channels')
        if isinstance(channels, dict):
            for name in DEFAULT_SETTINGS['channels']:
                value = channels.get(name, '')
                if isinstance(value, str) and len(value) <= 512:
                    data['channels'][name] = value
        return data

    def snapshot(self):
        with self.lock:
            return json.loads(json.dumps(self.data))

    def public(self):
        data = self.snapshot()
        data['channels'] = {
            'bark': bool(data['channels']['bark']),
            'serverchan': _mask(data['channels']['serverchan']),
            'pushplus': _mask(data['channels']['pushplus']),
        }
        data['active'] = bool(data['enabled'] and any(data['channels'].values()))
        return data

    def update(self, payload):
        if not isinstance(payload, dict):
            raise ValueError('请提交 JSON 对象。')
        with self.lock:
            updated = json.loads(json.dumps(self.data))
            if 'enabled' in payload:
                updated['enabled'] = bool(payload['enabled'])
            if 'min_interval' in payload:
                interval = payload['min_interval']
                if isinstance(interval, bool) or not isinstance(interval, int) or not (
                        MIN_INTERVAL_RANGE[0] <= interval <= MIN_INTERVAL_RANGE[1]):
                    raise ValueError('通知间隔须为 0～86400 秒。')
                updated['min_interval'] = interval
            channels = payload.get('channels')
            if channels is not None:
                if not isinstance(channels, dict):
                    raise ValueError('推送渠道配置格式无效。')
                for name in DEFAULT_SETTINGS['channels']:
                    if name not in channels:
                        continue
                    value = channels[name]
                    if not isinstance(value, str) or len(value) > 512:
                        raise ValueError(f'{name} 配置过长或格式无效。')
                    if value and not self._valid_channel(name, value):
                        raise ValueError(f'{name} 配置格式无效。')
                    updated['channels'][name] = value.strip()
            if self.storage is not None:
                try:
                    self.storage.save_activity_data(STATE_KEY, updated)
                except LoginStorageError as error:
                    raise ValueError(str(error)) from error
            self.data = updated
        return self.public()

    @staticmethod
    def _valid_channel(name, value):
        if name == 'bark':
            try:
                assert_safe_url(value, allow_http=True)
                return True
            except ValueError:
                return False
        if name == 'serverchan':
            return bool(SERVERCHAN_RE.fullmatch(value))
        if name == 'pushplus':
            return bool(PUSHPLUS_RE.fullmatch(value))
        return False


class Notifier:
    def __init__(self, settings):
        self.settings = settings
        self.last_sent = {}
        self.lock = threading.RLock()

    def send(self, title, message, *, key=None):
        config = self.settings.snapshot()
        if not config['enabled']:
            return {'sent': [], 'skipped': 'disabled'}
        now = time.time()
        with self.lock:
            if key and now - self.last_sent.get(key, 0) < config['min_interval']:
                return {'sent': [], 'skipped': 'rate_limited'}
            self.last_sent[key or 'manual'] = now
        title = _redact(title)[:120]
        message = _redact(message)[:2000]
        channels = config['channels']
        try:
            ok = upstream_notify(title, message, channels['bark'],
                                 channels['serverchan'], channels['pushplus'])
        except Exception as error:
            logging.getLogger(__name__).warning('推送失败：%s', _redact(error))
            ok = False
        sent = [name for name in ('bark', 'serverchan', 'pushplus') if channels[name]] if ok else []
        return {'sent': sent, 'skipped': '' if ok else 'no_channels'}


class ErrorLogHandler(logging.Handler):
    def __init__(self, notifier):
        super().__init__(logging.ERROR)
        self.notifier = notifier
        self.last = 0

    def emit(self, record):
        now = time.time()
        if now - self.last < 600:
            return
        self.last = now
        try:
            self.notifier.send('本地工具台异常', self.format(record)[:500], key='log-error')
        except Exception:
            pass


class NotificationScheduler:
    def __init__(self, app, storage):
        self.app = app
        self.notifier = Notifier(NotificationSettings(storage))
        self.handler = None
        self.lock = threading.RLock()

    def start(self):
        with self.lock:
            if self.handler is None:
                self.handler = ErrorLogHandler(self.notifier)
                self.handler.setFormatter(logging.Formatter('%(asctime)s %(levelname)s %(name)s: %(message)s'))
                logging.getLogger().addHandler(self.handler)

    def metadata(self):
        config = self.notifier.settings.public()
        return {'active': config['active'], 'channels': config['channels']}

    @staticmethod
    def busy_login(login_id):
        return False

    @staticmethod
    def forget(login_id):
        return None

    def stop(self, wait=True):
        with self.lock:
            if self.handler is not None:
                logging.getLogger().removeHandler(self.handler)
                self.handler.close()
                self.handler = None


class Controller:
    def __init__(self, app, storage):
        self.deleted = False
        self.scheduler = NotificationScheduler(app, storage)

    @property
    def notifier(self):
        return self.scheduler.notifier

    def metadata(self):
        return self.scheduler.metadata()

    def busy_login(self, login_id):
        return self.scheduler.busy_login(login_id)

    def forget(self, login_id):
        self.scheduler.forget(login_id)

    def stop(self, wait=True):
        self.scheduler.stop(wait=wait)


def register(app, credentials, accounts, storage):
    controller = Controller(app, storage)
    blueprint = Blueprint('notifications', __name__)

    @blueprint.before_request
    def available():
        if controller.deleted:
            return jsonify(error='消息推送已永久移除。', code='PLATFORM_DELETED'), 410
        return None

    @blueprint.get('/notifications')
    def page():
        return render_template('notifications.html')

    @blueprint.get('/api/notifications/settings')
    def settings():
        return jsonify(controller.notifier.settings.public())

    @blueprint.post('/api/notifications/settings')
    def update_settings():
        try:
            return jsonify(controller.notifier.settings.update(request.get_json(silent=True)))
        except ValueError as error:
            return jsonify(error=str(error)), 400

    @blueprint.post('/api/notifications/test')
    def test():
        return jsonify(controller.notifier.send('推送测试', '本地工具台推送测试消息。', key='manual-test'))

    app.register_blueprint(blueprint)
    return controller
