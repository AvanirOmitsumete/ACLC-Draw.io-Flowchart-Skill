// Picks the browser used for the visual check. Any Chromium-based browser works
// (Google Chrome, Brave, Microsoft Edge, Chromium).
// Order: $FC_BROWSER, then "browserPath" from flowchart.config.json (passed in FC_BROWSER),
// then the first installed browser from the list below, then Playwright's "chrome" channel.
const fs = require('fs');
const path = require('path');

function candidates() {
  const e = process.env;
  const pf = [e['ProgramFiles'], e['ProgramFiles(x86)'], e['LOCALAPPDATA']].filter(Boolean);
  if (process.platform === 'win32') {
    const rel = [
      'Google\\Chrome\\Application\\chrome.exe',
      'BraveSoftware\\Brave-Browser\\Application\\brave.exe',
      'Microsoft\\Edge\\Application\\msedge.exe',
      'Chromium\\Application\\chrome.exe',
    ];
    return rel.flatMap(r => pf.map(b => path.join(b, r)));
  }
  if (process.platform === 'darwin') {
    return [
      '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
      '/Applications/Brave Browser.app/Contents/MacOS/Brave Browser',
      '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
      '/Applications/Chromium.app/Contents/MacOS/Chromium',
    ];
  }
  return ['/usr/bin/google-chrome', '/usr/bin/google-chrome-stable', '/usr/bin/brave-browser', '/usr/bin/brave',
          '/opt/brave.com/brave/brave', '/usr/bin/microsoft-edge', '/usr/bin/chromium', '/usr/bin/chromium-browser',
          '/snap/bin/chromium'];
}

function launchOptions() {
  const explicit = process.env.FC_BROWSER;
  if (explicit) {
    if (!fs.existsSync(explicit)) { console.error('Browser not found: ' + explicit + ' (check "browserPath" in flowchart.config.json or $FC_BROWSER)'); process.exit(2); }
    return { executablePath: explicit, headless: true };
  }
  const found = candidates().find(p => fs.existsSync(p));
  if (found) return { executablePath: found, headless: true };
  return { channel: 'chrome', headless: true };   // Playwright's own lookup; fails with a clear message
}

module.exports = { launchOptions };
