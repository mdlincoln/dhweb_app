const path = require('node:path');
const { defineConfig } = require('playwright/test');

module.exports = defineConfig({
  testDir: '.',
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL: 'http://127.0.0.1:8765',
    browserName: 'chromium',
    headless: true,
  },
  webServer: {
    command: 'python manage.py runserver 127.0.0.1:8765 --noreload',
    cwd: path.resolve(__dirname, '../../app'),
    url: 'http://127.0.0.1:8765/works',
    reuseExistingServer: false,
    env: {
      ...process.env,
      DJANGO_SETTINGS_MODULE: 'dhweb.local_browser_settings',
      PYTHONPATH: path.resolve(__dirname, '../../app'),
    },
    timeout: 30_000,
  },
});
