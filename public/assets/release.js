const MEDIFAIR_VERSION = '0.2.74';
const releaseInfo = fetch('/healthz', {cache:'no-store'}).then(r => r.ok ? r.json() : null).catch(() => null);
function ReleaseVersion() {
  const [info, setInfo] = React.useState(null);
  React.useEffect(() => {
    let active = true;
    releaseInfo.then(value => { if (active) setInfo(value); });
    return () => { active = false; };
  }, []);
  const remote = typeof info?.version==='string' && /^\d{1,6}\.\d{1,6}\.\d{1,6}$/.test(info.version) ?
    info.version.split('.').map(Number) : null;
  const local = MEDIFAIR_VERSION.split('.').map(Number);
  const delta = remote ? remote.map((part,index)=>part-local[index]).find(value=>value!==0) : 0;
  const outdated = delta > 0;
  const notice = 'Update available. Finish your current work before reloading.';
  const detail = outdated ? notice :
    typeof info?.commit==='string' && info.commit ? `Deployment ${info.commit.slice(0,7)}` : `Release ${MEDIFAIR_VERSION}`;
  const h = React.createElement;
  return h('small', {className:'release-version',title:detail},
    h('span',{className:'visually-hidden'},'Application version '),
    `v${MEDIFAIR_VERSION}`,
    outdated && h('span',{'aria-hidden':true},' *'),
    h('span',{className:'visually-hidden','aria-live':'polite'},outdated ? notice : ''));
}

function UploadStatus() {
  const h = React.createElement;
  const unknown = 'Could not check current upload status.';
  const offline = 'You’re offline. Reconnect and check upload status again.';
  const [status, setStatus] = React.useState('Checking upload status…');
  const [checking, setChecking] = React.useState(true);
  const request = React.useRef(null);
  function cancel() {
    const pending = request.current;
    request.current = null;
    pending?.abort();
  }
  function showOffline() {
    cancel();
    setStatus(offline);
    setChecking(false);
  }
  async function check() {
    if (navigator.onLine === false) {
      showOffline();
      return;
    }
    if (request.current) return;
    const controller = new AbortController();
    request.current = controller;
    setChecking(true);
    setStatus('Checking upload status…');
    const timeout = setTimeout(() => controller.abort(), 8000);
    let result = unknown;
    try {
      const response = await fetch('/healthz', {cache:'no-store', signal:controller.signal});
      const value = response.ok ? await response.json() : null;
      if (value?.status === 'ok' && typeof value.uploads_enabled === 'boolean' &&
          typeof value.uploads_disabled === 'boolean' && !(value.uploads_enabled && value.uploads_disabled)) {
        if (value.uploads_disabled) result = 'Bill uploads are paused. Samples still work.';
        else if (value.uploads_enabled) result = 'Bill uploads are enabled. Provider availability has not been tested.';
        else result = 'Bill uploads are not configured on this deployment.';
      }
    } catch {
      // A failed status request is not evidence that uploads are disabled.
    } finally {
      clearTimeout(timeout);
      if (request.current === controller) {
        request.current = null;
        setStatus(navigator.onLine === false ? offline : result);
        setChecking(false);
      }
    }
  }
  React.useEffect(() => {
    window.addEventListener('offline', showOffline);
    check();
    return () => {
      window.removeEventListener('offline', showOffline);
      cancel();
    };
  }, []);
  return h('section',{className:'upload-status','aria-label':'Bill upload status'},
    h('p',{role:'status'},status),
    h('button',{type:'button','aria-disabled':checking,onClick:check},'Check upload status'));
}
