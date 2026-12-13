// Local tab timestamps and history expiry only. No URL collection or network requests.
const MAX_IDLE = 8 * 60 * 60 * 1000;
const ALARM = 'soru-inactive-tab-cleanup';
const HISTORY_ALARM = 'soru-history-expiry';
const MAX_HISTORY_AGE = 90 * 24 * 60 * 60 * 1000;
async function pruneHistory() {
  if (!chrome.history?.deleteRange) return;
  await chrome.history.deleteRange({startTime: 0, endTime: Date.now() - MAX_HISTORY_AGE});
}
async function schedule() {
  if (!(await chrome.alarms.get(ALARM))) await chrome.alarms.create(ALARM, {periodInMinutes: 5});
  if (!(await chrome.alarms.get(HISTORY_ALARM))) await chrome.alarms.create(HISTORY_ALARM, {periodInMinutes: 60});
}
async function clean() {
  const now = Date.now();
  const tabs = await chrome.tabs.query({});
  for (const tab of tabs) {
    if (tab.active || !Number.isFinite(tab.lastAccessed) || now - tab.lastAccessed < MAX_IDLE) continue;
    // Recheck activation immediately before removing. Do not force-close active tabs.
    try {
      const current = await chrome.tabs.get(tab.id);
      if (!current.active && Number.isFinite(current.lastAccessed) && Date.now() - current.lastAccessed >= MAX_IDLE) await chrome.tabs.remove(tab.id);
    } catch (_) { /* tab was closed elsewhere */ }
  }
}
function init() { schedule().catch(console.error); pruneHistory().catch(console.error); }
chrome.runtime.onInstalled.addListener(init);
chrome.runtime.onStartup.addListener(init);
chrome.alarms.onAlarm.addListener(alarm => { if (alarm.name === ALARM) clean().catch(console.error); if (alarm.name === HISTORY_ALARM) pruneHistory().catch(console.error); });
schedule().catch(console.error);
