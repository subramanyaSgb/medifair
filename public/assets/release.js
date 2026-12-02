const MEDIFAIR_VERSION = '0.2.0';
const releaseBar = document.getElementById('release-version');
releaseBar.textContent = `MediFair v${MEDIFAIR_VERSION}`;
fetch('/healthz', {cache:'no-store'}).then(r => r.ok ? r.json() : Promise.reject()).then(info => {
  if (info.version !== MEDIFAIR_VERSION) {
    releaseBar.textContent = `MediFair v${MEDIFAIR_VERSION} · Update available — reload`;
  } else if (info.commit) {
    releaseBar.textContent = `MediFair v${MEDIFAIR_VERSION} · ${info.commit.slice(0,7)}`;
  }
}).catch(() => { releaseBar.title = 'Release loaded in this browser; server version could not be checked.'; });
