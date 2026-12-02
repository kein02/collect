(() => {
  const form = document.getElementById('notification-form');
  const feedback = document.getElementById('notification-feedback');
  const enabled = document.getElementById('notification-enabled');
  const interval = document.getElementById('notification-interval');
  const bark = document.getElementById('notification-bark');
  const serverchan = document.getElementById('notification-serverchan');
  const pushplus = document.getElementById('notification-pushplus');
  const save = document.getElementById('notification-save');
  const test = document.getElementById('notification-test');

  async function csrf() {
    const response = await fetch('/api/csrf');
    const data = await response.json();
    return data.csrf_token;
  }

  function show(message, success) {
    feedback.textContent = message;
    feedback.classList.toggle('success', Boolean(success));
    feedback.hidden = false;
  }

  async function load() {
    const response = await fetch('/api/notifications/settings');
    if (!response.ok) throw new Error('读取设置失败');
    const data = await response.json();
    enabled.checked = Boolean(data.enabled);
    interval.value = String(data.min_interval ?? 600);
    bark.value = data.channels.bark ? 'https://api.day.app/…' : '';
    bark.dataset.configured = data.channels.bark ? '1' : '';
    serverchan.placeholder = data.channels.serverchan ? '当前：' + data.channels.serverchan + '，留空保持不变' : 'SendKey';
    pushplus.placeholder = data.channels.pushplus ? '当前：' + data.channels.pushplus + '，留空保持不变' : '32 位令牌';
  }

  function payload() {
    const channels = {};
    if (bark.value && bark.dataset.configured && bark.value === 'https://api.day.app/…') {
      // keep existing value when the masked placeholder is submitted unchanged
    } else {
      channels.bark = bark.value;
    }
    if (serverchan.value) channels.serverchan = serverchan.value;
    if (pushplus.value) channels.pushplus = pushplus.value;
    return {enabled: enabled.checked, min_interval: Number(interval.value) || 600, channels};
  }

  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    save.disabled = test.disabled = true;
    try {
      const response = await fetch('/api/notifications/settings', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': await csrf()},
        body: JSON.stringify(payload()),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || '保存失败');
      show('设置已保存。', true);
      await load();
    } catch (error) {
      show(error.message || '保存失败', false);
    } finally {
      save.disabled = test.disabled = false;
    }
  });

  test.addEventListener('click', async () => {
    save.disabled = test.disabled = true;
    try {
      const response = await fetch('/api/notifications/test', {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-CSRF-Token': await csrf()},
        body: '{}',
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.error || '测试失败');
      show(data.sent && data.sent.length ? '测试消息已发送到：' + data.sent.join('、') : '未发送：' + (data.skipped || '未配置渠道'),
           Boolean(data.sent && data.sent.length));
    } catch (error) {
      show(error.message || '测试失败', false);
    } finally {
      save.disabled = test.disabled = false;
    }
  });

  load().catch((error) => show(error.message || '加载失败', false));
})();
